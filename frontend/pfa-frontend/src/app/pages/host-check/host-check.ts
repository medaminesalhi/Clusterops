import { Component, OnInit, computed, signal } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { SshSessionService } from '../../core/services/ssh-session.service';
import { HostCheckService, HostCheckResponse } from '../../core/services/host-check.service';
import { HostSessionService } from '../../core/services/host-session.service';
type UiStatus = 'idle' | 'running' | 'ok' | 'warning' | 'error';

@Component({
  selector: 'app-host-check',
  standalone: true,
  imports: [CommonModule, RouterLink, DatePipe],
  templateUrl: './host-check.html',
  styleUrl: './host-check.css'
})
export class HostCheckComponent implements OnInit {
  ip = '';
  user = '';
  password = '';

  status = signal<UiStatus>('idle');
  loading = signal(false);

  consoleOutput = signal('');
  lastError = signal('');
  lastSuggestion = signal<string[]>([]);
  lastCheckAt = signal<Date | null>(null);

  vagrantOk = signal<boolean | null>(null);
  vagrantVersion = signal('Non vérifié');

  virtualBoxOk = signal<boolean | null>(null);
  virtualBoxVersion = signal('Non vérifié');

  ramOk = signal<boolean | null>(null);
  ramTotal = signal<string>('Non vérifié');
  ramFree = signal<string>('Non vérifié');

  cpuOk = signal<boolean | null>(null);
  cpuCores = signal<string>('Non vérifié');

  diskOk = signal<boolean | null>(null);
  diskFree = signal<string>('Non vérifié');

  readonly canRun = computed(() => {
    return !!this.ip.trim() && !!this.user.trim() && !!this.password.trim() && !this.loading();
  });

  readonly detectedToolsCount = computed(() => {
    let count = 0;
    if (this.vagrantOk() === true) count++;
    if (this.virtualBoxOk() === true) count++;
    return count;
  });

  readonly globalResourcesOk = computed(() => {
    return this.ramOk() === true && this.cpuOk() === true && this.diskOk() === true;
  });

  constructor(
    private sshSession: SshSessionService,
    private hostCheckService: HostCheckService,
    private hostSession: HostSessionService 
  ) {}

  ngOnInit(): void {
    const saved = this.sshSession.load();

    if (saved) {
      this.ip = saved.ip || '';
      this.user = saved.user || '';
      this.password = saved.password || '';
    }

    this.appendLog('INFO', 'Module de vérification hôte prêt.');
    if (!this.ip || !this.user || !this.password) {
      this.appendLog('WARN', 'Aucune session SSH active. Veuillez d’abord valider la connexion SSH.');
    }
  }

  runHostCheck(): void {
    if (!this.canRun()) {
      this.appendLog('WARN', 'Impossible de lancer la vérification : session SSH absente ou incomplète.');
      return;
    }

    this.loading.set(true);
    this.status.set('running');
    this.lastError.set('');
    this.lastSuggestion.set([]);

    this.appendLog('INFO', 'Démarrage de la vérification de la machine hôte...');
    this.appendLog('INFO', `Hôte cible: ${this.ip}`);
    this.appendLog('INFO', `Utilisateur: ${this.user}`);

    this.hostCheckService
      .checkHost({
        ip: this.ip.trim(),
        user: this.user.trim(),
        password: this.password
      })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (response) => this.handleResponse(response),
        error: (err) => this.handleFrontendError(err)
      });
  }

  clearConsole(): void {
    this.consoleOutput.set('');
    this.appendLog('INFO', 'Console réinitialisée.');
  }

  private handleResponse(response: HostCheckResponse): void {
    this.lastCheckAt.set(new Date());

    if (response.checks?.vagrant) {
      this.vagrantOk.set(response.checks.vagrant.ok);
      this.vagrantVersion.set(
        response.checks.vagrant.version || response.checks.vagrant.message || 'Détecté'
      );
    }

    if (response.checks?.virtualbox) {
      this.virtualBoxOk.set(response.checks.virtualbox.ok);
      this.virtualBoxVersion.set(
        response.checks.virtualbox.version || response.checks.virtualbox.message || 'Détecté'
      );
    }

    if (response.checks?.ram) {
      this.ramOk.set(response.checks.ram.ok);
      this.ramTotal.set(
        response.checks.ram.total_gb !== undefined
          ? `${response.checks.ram.total_gb} GB`
          : 'Indisponible'
      );
      this.ramFree.set(
        response.checks.ram.free_gb !== undefined
          ? `${response.checks.ram.free_gb} GB`
          : 'Indisponible'
      );
    }

    if (response.checks?.cpu) {
      this.cpuOk.set(response.checks.cpu.ok);
      this.cpuCores.set(
        response.checks.cpu.cores !== undefined
          ? `${response.checks.cpu.cores} cœurs`
          : 'Indisponible'
      );
    }

    if (response.checks?.disk) {
      this.diskOk.set(response.checks.disk.ok);
      this.diskFree.set(
        response.checks.disk.free_gb !== undefined
          ? `${response.checks.disk.free_gb} GB`
          : 'Indisponible'
      );
    }

    if (response.ok) {
      this.status.set('ok');
      this.appendLog('SUCCESS', 'Vérification hôte terminée avec succès.');
    } else {
      this.status.set('warning');

      const errorText =
        response.error?.trim() ||
        response.stderr?.trim() ||
        'La vérification s’est terminée avec des avertissements ou des erreurs.';

      this.lastError.set(errorText);
      this.lastSuggestion.set(response.suggestions || []);
      this.appendLog('WARN', 'La vérification hôte a signalé des problèmes.');
      this.appendLog('WARN', errorText);
    }

    if (response.stdout?.trim()) {
      this.appendBlock('STDOUT', response.stdout);
    }

    if (response.stderr?.trim()) {
      this.appendBlock('STDERR', response.stderr);
    }

    this.appendLog('DONE', `Code retour = ${response.code ?? 'N/A'}`);
    this.hostSession.save({
  ip: this.ip,
  user: this.user,
  lastCheckAt: this.lastCheckAt()?.toISOString(),
  vagrantOk: this.vagrantOk(),
  virtualBoxOk: this.virtualBoxOk(),
  ramTotalGb: response.checks?.ram?.total_gb ?? null,
  ramFreeGb: response.checks?.ram?.free_gb ?? null,
  cpuCores: response.checks?.cpu?.cores ?? null,
  diskFreeGb: response.checks?.disk?.free_gb ?? null,
  status: this.status()
});
  }

  private handleFrontendError(err: unknown): void {
    this.status.set('error');

    let message = 'Impossible de joindre le backend de vérification hôte.';
    let suggestions: string[] = [
      'Vérifiez que le backend Flask est lancé.',
      'Vérifiez que la route POST /api/host/check existe.',
      'Vérifiez la console du navigateur et celle du backend.'
    ];

    if (typeof err === 'object' && err !== null && 'error' in err) {
      const payload = (err as { error?: { error?: string; suggestions?: string[] } }).error;
      if (payload?.error) {
        message = payload.error;
      }
      if (payload?.suggestions?.length) {
        suggestions = payload.suggestions;
      }
    }

    this.lastError.set(message);
    this.lastSuggestion.set(suggestions);

    this.appendLog('ERROR', message);
  }

  badgeClass(value: boolean | null): string {
    if (value === true) return 'ok';
    if (value === false) return 'error';
    return 'idle';
  }

  badgeLabel(value: boolean | null): string {
    if (value === true) return 'OK';
    if (value === false) return 'Erreur';
    return 'Non vérifié';
  }

  globalStatusLabel(): string {
    if (this.status() === 'running') return 'Analyse en cours';
    if (this.status() === 'ok') return 'Hôte validé';
    if (this.status() === 'warning') return 'Validation partielle';
    if (this.status() === 'error') return 'Échec';
    return 'Non vérifié';
  }

  private appendLog(type: string, message: string): void {
    const time = new Date().toLocaleTimeString();
    const line = `[${time}] ${type.padEnd(7, ' ')} ${message}\n`;
    this.consoleOutput.update((prev) => prev + line);
  }

  private appendBlock(label: string, content: string): void {
    const trimmed = content.trim();
    if (!trimmed) return;

    this.consoleOutput.update((prev) => {
      return `${prev}--- ${label} ---\n${trimmed}\n\n`;
    });
  }
   
}