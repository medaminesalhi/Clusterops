import { Component, OnInit, computed, signal } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { SshService, SshApiResponse } from '../../core/services/ssh.service';
import { SshSessionService } from '../../core/services/ssh-session.service';

type UiStatus = 'idle' | 'running' | 'ok' | 'error';

@Component({
  selector: 'app-ssh-connection',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, DatePipe],
  templateUrl: './ssh-connection.html',
  styleUrl: './ssh-connection.css'
})
export class SshConnectionComponent implements OnInit {
  ip = '';
  user = '';
  password = '';

  status = signal<UiStatus>('idle');
  loading = signal(false);

  consoleOutput = signal('');
  lastError = signal('');
  lastSuggestion = signal<string[]>([]);
  lastTestAt = signal<Date | null>(null);

  readonly canSubmit = computed(() => {
    return !!this.ip.trim() && !!this.user.trim() && !!this.password.trim() && !this.loading();
  });

  constructor(
    private sshService: SshService,
    private sshSession: SshSessionService
  ) {}

  ngOnInit(): void {
    const saved = this.sshSession.load();
    if (saved) {
      this.ip = saved.ip || '';
      this.user = saved.user || '';
      this.password = saved.password || '';
      this.status.set(saved.lastStatus || 'idle');
      this.lastTestAt.set(saved.lastTestAt ? new Date(saved.lastTestAt) : null);
    }

    this.appendLog('INFO', 'Module SSH prêt. Renseignez les coordonnées du poste cible.');
  }

  testConnection(): void {
    if (!this.canRun()) {
      this.appendLog('WARN', 'Veuillez remplir IP, utilisateur et mot de passe.');
      return;
    }

    this.loading.set(true);
    this.status.set('running');
    this.lastError.set('');
    this.lastSuggestion.set([]);

    this.appendLog('INFO', 'Démarrage du test SSH...');
    this.appendLog('INFO', `Connexion à ${this.ip}:22`);
    this.appendLog('INFO', `Utilisateur: ${this.user}`);

    this.sshService
      .testConnection({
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

  clearSession(): void {
    this.ip = '';
    this.user = '';
    this.password = '';
    this.status.set('idle');
    this.lastError.set('');
    this.lastSuggestion.set([]);
    this.lastTestAt.set(null);
    this.sshSession.clear();
    this.consoleOutput.set('');
    this.appendLog('INFO', 'Session SSH effacée.');
  }

  canRun(): boolean {
    return !!this.ip.trim() && !!this.user.trim() && !!this.password.trim() && !this.loading();
  }

  private handleResponse(response: SshApiResponse): void {
    this.lastTestAt.set(new Date());

    if (response.ok) {
      this.status.set('ok');
      this.appendLog('SUCCESS', 'Connexion SSH validée.');
      if (response.stdout?.trim()) {
        this.appendBlock('STDOUT', response.stdout);
      }
      if (response.stderr?.trim()) {
        this.appendBlock('STDERR', response.stderr);
      }
      this.appendLog('DONE', `Code retour = ${response.code ?? 0}`);
      this.persistSession();
      return;
    }

    this.status.set('error');
    const errorText =
      response.error?.trim() ||
      response.stderr?.trim() ||
      'Une erreur SSH inconnue est survenue.';

    this.lastError.set(errorText);
    this.lastSuggestion.set(response.suggestions || []);

    this.appendLog('ERROR', 'Échec du test SSH.');
    if (response.stdout?.trim()) {
      this.appendBlock('STDOUT', response.stdout);
    }
    if (response.stderr?.trim()) {
      this.appendBlock('STDERR', response.stderr);
    }
    if (response.error?.trim()) {
      this.appendLog('ERROR', response.error);
    }
    this.appendLog('DONE', `Code retour = ${response.code ?? 'N/A'}`);
    this.persistSession();
  }

  private handleFrontendError(err: unknown): void {
    this.status.set('error');

    let message = 'Impossible de joindre le backend Flask.';
    let suggestions: string[] = [
      'Vérifiez que Flask est lancé sur http://127.0.0.1:5000.',
      'Vérifiez que l’endpoint /api/ssh/test existe.',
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

  private persistSession(): void {
    this.sshSession.save({
      ip: this.ip.trim(),
      user: this.user.trim(),
      password: this.password,
      lastStatus: this.status(),
      lastTestAt: this.lastTestAt()?.toISOString()
    });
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