import { Component, OnInit, computed, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { HostSessionService } from '../../core/services/host-session.service';
import {
  InfrastructureSessionService,
  InfrastructureDraft,
  VmDraft,
  NetworkMode,
  OsProfile
} from '../../core/services/infrastructure-session.service';

type ValidationLevel = 'ok' | 'warning' | 'error';

interface ValidationItem {
  label: string;
  level: ValidationLevel;
  message: string;
}

@Component({
  selector: 'app-infrastructure',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './infrastructure.html',
  styleUrl: './infrastructure.css'
})
export class InfrastructureComponent implements OnInit {
  clusterName = 'bigdata-cluster';
  networkMode: NetworkMode = 'nat-private';
  osProfile: OsProfile = 'jammy';
  box = 'ubuntu/jammy64';
  privateNetworkPrefix = '192.168.56';

  hostRamFreeGb = signal<number | null>(null);
  hostRamTotalGb = signal<number | null>(null);
  hostCpuCores = signal<number | null>(null);
  hostDiskFreeGb = signal<number | null>(null);

  nextVmId = 3;

  vms = signal<VmDraft[]>([
    {
      id: 1,
      name: 'master',
      cpu: 2,
      ram: 4096,
      disk: 40,
      privateIp: '192.168.56.10'
    },
    {
      id: 2,
      name: 'worker1',
      cpu: 2,
      ram: 2048,
      disk: 30,
      privateIp: '192.168.56.11'
    }
  ]);

  readonly vmCount = computed(() => this.vms().length);

  readonly totalCpu = computed(() =>
    this.vms().reduce((sum, vm) => sum + Number(vm.cpu || 0), 0)
  );

  readonly totalRamMb = computed(() =>
    this.vms().reduce((sum, vm) => sum + Number(vm.ram || 0), 0)
  );

  readonly totalRamGb = computed(() =>
    +(this.totalRamMb() / 1024).toFixed(2)
  );

  readonly totalDiskGb = computed(() =>
    this.vms().reduce((sum, vm) => sum + Number(vm.disk || 0), 0)
  );

  readonly networkOptions = [
    {
      value: 'nat-private',
      label: 'NAT + Private Network',
      description: 'Accès internet + communication interne entre les VM'
    }
  ] as const;

  readonly osOptions = [
    {
      value: 'ubuntu',
      label: 'Ubuntu',
      box: 'generic/ubuntu2204',
      description: 'Ubuntu standard pour serveur ou usage général'
    },
    {
      value: 'lubuntu',
      label: 'Lubuntu',
      box: 'perk/ubuntu-2204-lubuntu',
      description: 'Ubuntu léger avec interface graphique'
    },
    {
      value: 'jammy',
      label: 'Jammy',
      box: 'ubuntu/jammy64',
      description: 'Ubuntu Jammy 22.04, léger et recommandé pour le cluster'
    }
  ] as const;

  readonly validationItems = computed<ValidationItem[]>(() => {
    const items: ValidationItem[] = [];
    const vms = this.vms();

    if (vms.length < 2) {
      items.push({
        label: 'Nombre minimal de VM',
        level: 'error',
        message: 'Un cluster doit contenir au minimum 2 machines virtuelles.'
      });
    } else {
      items.push({
        label: 'Nombre minimal de VM',
        level: 'ok',
        message: `Nombre de VM valide : ${vms.length}.`
      });
    }

    const names = vms.map(vm => vm.name.trim().toLowerCase()).filter(Boolean);
    const uniqueNames = new Set(names);
    if (names.length !== uniqueNames.size || names.some(n => !n)) {
      items.push({
        label: 'Noms de VM',
        level: 'error',
        message: 'Chaque VM doit avoir un nom unique et non vide.'
      });
    } else {
      items.push({
        label: 'Noms de VM',
        level: 'ok',
        message: 'Tous les noms de VM sont valides et uniques.'
      });
    }

    const ips = vms.map(vm => vm.privateIp.trim()).filter(Boolean);
    const uniqueIps = new Set(ips);
    if (ips.length !== uniqueIps.size || ips.some(ip => !ip)) {
      items.push({
        label: 'Adresses IP privées',
        level: 'error',
        message: 'Chaque VM doit avoir une IP privée unique.'
      });
    } else {
      items.push({
        label: 'Adresses IP privées',
        level: 'ok',
        message: 'Les adresses IP privées sont uniques.'
      });
    }

    items.push({
      label: 'Mode réseau du cluster',
      level: 'ok',
      message: 'Le mode réseau sélectionné convient au cluster.'
    });

    const cpuHost = this.hostCpuCores();
    const ramHost = this.hostRamFreeGb();
    const diskHost = this.hostDiskFreeGb();

    if (cpuHost !== null) {
      if (this.totalCpu() > cpuHost) {
        items.push({
          label: 'Budget CPU',
          level: 'error',
          message: `CPU insuffisant : ${this.totalCpu()} demandés pour ${cpuHost} disponibles.`
        });
      } else if (cpuHost > 0 && this.totalCpu() / cpuHost >= 0.85) {
        items.push({
          label: 'Budget CPU',
          level: 'warning',
          message: `CPU proche de la limite : ${this.totalCpu()} / ${cpuHost}.`
        });
      } else {
        items.push({
          label: 'Budget CPU',
          level: 'ok',
          message: `CPU compatible : ${this.totalCpu()} / ${cpuHost}.`
        });
      }
    }

    if (ramHost !== null) {
      if (this.totalRamGb() > ramHost) {
        items.push({
          label: 'Budget RAM',
          level: 'error',
          message: `RAM insuffisante : ${this.totalRamGb()} GB demandés pour ${ramHost} GB libres.`
        });
      } else if (ramHost > 0 && this.totalRamGb() / ramHost >= 0.85) {
        items.push({
          label: 'Budget RAM',
          level: 'warning',
          message: `RAM proche de la limite : ${this.totalRamGb()} / ${ramHost} GB.`
        });
      } else {
        items.push({
          label: 'Budget RAM',
          level: 'ok',
          message: `RAM compatible : ${this.totalRamGb()} / ${ramHost} GB.`
        });
      }
    }

    if (diskHost !== null) {
      if (this.totalDiskGb() > diskHost) {
        items.push({
          label: 'Budget disque',
          level: 'error',
          message: `Disque insuffisant : ${this.totalDiskGb()} GB demandés pour ${diskHost} GB libres.`
        });
      } else if (diskHost > 0 && this.totalDiskGb() / diskHost >= 0.85) {
        items.push({
          label: 'Budget disque',
          level: 'warning',
          message: `Disque proche de la limite : ${this.totalDiskGb()} / ${diskHost} GB.`
        });
      } else {
        items.push({
          label: 'Budget disque',
          level: 'ok',
          message: `Disque compatible : ${this.totalDiskGb()} / ${diskHost} GB.`
        });
      }
    }

    return items;
  });

  readonly errorCount = computed(() =>
    this.validationItems().filter(item => item.level === 'error').length
  );

  readonly warningCount = computed(() =>
    this.validationItems().filter(item => item.level === 'warning').length
  );

  readonly isInfrastructureValid = computed(() => this.errorCount() === 0);

  constructor(
    private hostSession: HostSessionService,
    private infrastructureSession: InfrastructureSessionService,
    private router: Router
  ) {}

  ngOnInit(): void {
    const host = this.hostSession.load();
    if (host) {
      this.hostRamFreeGb.set(host.ramFreeGb ?? null);
      this.hostRamTotalGb.set(host.ramTotalGb ?? null);
      this.hostCpuCores.set(host.cpuCores ?? null);
      this.hostDiskFreeGb.set(host.diskFreeGb ?? null);
    }

    const savedDraft = this.infrastructureSession.load();
    if (savedDraft) {
      this.clusterName = savedDraft.clusterName;
      this.networkMode = savedDraft.networkMode;
      this.osProfile = savedDraft.osProfile;
      this.box = savedDraft.box;
      this.privateNetworkPrefix = savedDraft.privateNetworkPrefix;
      this.vms.set(savedDraft.vms);
      this.nextVmId = Math.max(...savedDraft.vms.map(vm => vm.id), 0) + 1;
    }
  }

  updateOsProfile(profile: OsProfile): void {
    this.osProfile = profile;
    const selected = this.osOptions.find(item => item.value === profile);
    if (selected) {
      this.box = selected.box;
    }
    this.persistDraft();
  }

  addVm(): void {
    const nextIndex = this.vms().length + 10;
    const workerNumber = this.vms().filter(vm => vm.name.startsWith('worker')).length + 1;

    const newVm: VmDraft = {
      id: this.nextVmId++,
      name: `worker${workerNumber}`,
      cpu: 2,
      ram: 2048,
      disk: 30,
      privateIp: `${this.privateNetworkPrefix}.${nextIndex}`
    };

    this.vms.update(list => [...list, newVm]);
    this.persistDraft();
  }

  removeVm(id: number): void {
    this.vms.update(list => list.filter(vm => vm.id !== id));
    this.persistDraft();
  }

  updateVm(): void {
    this.vms.update(list => [...list]);
    this.persistDraft();
  }

  applyPrefixToIps(): void {
    this.vms.update(list =>
      list.map((vm, index) => {
        const suffix = 10 + index;
        return {
          ...vm,
          privateIp: `${this.privateNetworkPrefix}.${suffix}`
        };
      })
    );
    this.persistDraft();
  }

  saveDraft(): void {
    this.persistDraft();
  }

  resetDraft(): void {
    this.clusterName = 'bigdata-cluster';
    this.networkMode = 'nat-private';
    this.osProfile = 'jammy';
    this.box = 'ubuntu/jammy64';
    this.privateNetworkPrefix = '192.168.56';
    this.vms.set([
      {
        id: 1,
        name: 'master',
        cpu: 2,
        ram: 4096,
        disk: 40,
        privateIp: '192.168.56.10'
      },
      {
        id: 2,
        name: 'worker1',
        cpu: 2,
        ram: 2048,
        disk: 30,
        privateIp: '192.168.56.11'
      }
    ]);
    this.nextVmId = 3;
    this.persistDraft();
  }

  goToServices(): void {
    this.persistDraft();

    if (!this.isInfrastructureValid()) {
      return;
    }

    this.router.navigate(['/app/services']);
  }

  validationBadgeClass(level: ValidationLevel): string {
    if (level === 'ok') return 'ok';
    if (level === 'warning') return 'warning';
    return 'error';
  }

  private persistDraft(): void {
    const draft: InfrastructureDraft = {
      clusterName: this.clusterName,
      networkMode: this.networkMode,
      osProfile: this.osProfile,
      box: this.box,
      privateNetworkPrefix: this.privateNetworkPrefix,
      vms: this.vms()
    };

    this.infrastructureSession.save(draft);
  }
}