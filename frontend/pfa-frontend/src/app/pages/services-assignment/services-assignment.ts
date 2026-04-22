import { Component, OnInit, computed, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  InfrastructureSessionService,
  VmDraft
} from '../../core/services/infrastructure-session.service';

import {
  ServicesSessionService,
  ServicesDraft,
  VmServiceAssignment,
  HadoopMode,
  HadoopServiceRole,
  SparkMode,
  ServiceRole,
  KafkaMode,
  KafkaServiceRole
} from '../../core/services/services-session.service';

import {
  ServicesApiService,
  ServicesValidateResponse
} from '../../core/services/services-api.service';

type ValidationLevel = 'ok' | 'warning' | 'error';

interface ValidationItem {
  label: string;
  level: ValidationLevel;
  message: string;
}

type SparkServiceRole = 'spark-master' | 'spark-worker';

interface UiVmServiceAssignment {
  vmName: string;
  roles: ServiceRole[];
}

@Component({
  selector: 'app-services-assignment',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './services-assignment.html',
  styleUrl: './services-assignment.css'
})
export class ServicesAssignmentComponent implements OnInit {
  clusterName = '';
  networkMode = '';
  box = '';
  osProfile = '';

  vms = signal<VmDraft[]>([]);
  assignments = signal<UiVmServiceAssignment[]>([]);

  hadoopEnabled = true;
  sparkEnabled = false;
  kafkaEnabled = false;

  hadoopMode: HadoopMode = 'standard';
  sparkMode: SparkMode = 'standalone';
  kafkaMode: KafkaMode = 'combined';

  loading = signal(false);
  backendErrors = signal<string[]>([]);
  backendWarnings = signal<string[]>([]);
  backendSuggestions = signal<string[]>([]);

  private readonly hadoopRoles: HadoopServiceRole[] = [
    'namenode',
    'datanode',
    'resourcemanager',
    'nodemanager',
    'active-namenode',
    'standby-namenode',
    'journalnode'
  ];

  private readonly sparkRoles: SparkServiceRole[] = [
    'spark-master',
    'spark-worker'
  ];

  private readonly kafkaRoles: KafkaServiceRole[] = [
    'kafka-node',
    'kafka-broker',
    'kafka-controller'
  ];

  readonly infrastructureReady = computed(() => this.vms().length >= 2);

  readonly sparkModeLabel = computed(() => {
    if (this.sparkMode === 'standalone') return 'Spark Standalone';
    if (this.sparkMode === 'yarn') return 'Spark on YARN';
    return 'Spark on Hadoop HA';
  });

  readonly kafkaModeLabel = computed(() => {
    return this.kafkaMode === 'combined'
      ? 'Kafka combiné'
      : 'Kafka séparé';
  });

  readonly hadoopRoleOptions = computed<Array<{ key: HadoopServiceRole; label: string }>>(() => {
    if (this.hadoopMode === 'ha') {
      return [
        { key: 'active-namenode', label: 'Active NameNode' },
        { key: 'standby-namenode', label: 'Standby NameNode' },
        { key: 'journalnode', label: 'JournalNode' },
        { key: 'datanode', label: 'DataNode' },
        { key: 'resourcemanager', label: 'ResourceManager' },
        { key: 'nodemanager', label: 'NodeManager' }
      ];
    }

    return [
      { key: 'namenode', label: 'NameNode' },
      { key: 'datanode', label: 'DataNode' },
      { key: 'resourcemanager', label: 'ResourceManager' },
      { key: 'nodemanager', label: 'NodeManager' }
    ];
  });

  readonly sparkRoleOptions: Array<{ key: SparkServiceRole; label: string }> = [
    { key: 'spark-master', label: 'Spark Master' },
    { key: 'spark-worker', label: 'Spark Worker' }
  ];

  readonly kafkaRoleOptions = computed<Array<{ key: KafkaServiceRole; label: string }>>(() => {
    if (this.kafkaMode === 'combined') {
      return [{ key: 'kafka-node', label: 'Kafka Node (Broker + Controller)' }];
    }

    return [
      { key: 'kafka-broker', label: 'Kafka Broker' },
      { key: 'kafka-controller', label: 'Kafka Controller' }
    ];
  });

  readonly hadoopSummary = computed(() => {
    if (!this.hadoopEnabled) {
      return {
        mode: this.hadoopMode,
        namenodes: [] as string[],
        datanodes: [] as string[],
        journalnodes: [] as string[],
        resourcemanagers: [] as string[],
        nodemanagers: [] as string[]
      };
    }

    const all = this.assignments();

    const getNamesByRole = (role: HadoopServiceRole) =>
      all.filter(item => item.roles.includes(role)).map(item => item.vmName);

    if (this.hadoopMode === 'ha') {
      return {
        mode: this.hadoopMode,
        namenodes: [
          ...getNamesByRole('active-namenode'),
          ...getNamesByRole('standby-namenode')
        ],
        datanodes: getNamesByRole('datanode'),
        journalnodes: getNamesByRole('journalnode'),
        resourcemanagers: getNamesByRole('resourcemanager'),
        nodemanagers: getNamesByRole('nodemanager')
      };
    }

    return {
      mode: this.hadoopMode,
      namenodes: getNamesByRole('namenode'),
      datanodes: getNamesByRole('datanode'),
      journalnodes: [],
      resourcemanagers: getNamesByRole('resourcemanager'),
      nodemanagers: getNamesByRole('nodemanager')
    };
  });

  readonly sparkSummary = computed(() => {
    if (!this.sparkEnabled) {
      return {
        masters: [] as string[],
        workers: [] as string[]
      };
    }

    if (this.sparkMode !== 'standalone') {
      return {
        masters: [] as string[],
        workers: [] as string[]
      };
    }

    const all = this.assignments();

    return {
      masters: all
        .filter(item => item.roles.includes('spark-master'))
        .map(item => item.vmName),
      workers: all
        .filter(item => item.roles.includes('spark-worker'))
        .map(item => item.vmName)
    };
  });

  readonly kafkaSummary = computed(() => {
    if (!this.kafkaEnabled) {
      return {
        mode: this.kafkaMode,
        nodes: [] as string[],
        brokers: [] as string[],
        controllers: [] as string[]
      };
    }

    const all = this.assignments();

    return {
      mode: this.kafkaMode,
      nodes: all
        .filter(item => item.roles.includes('kafka-node'))
        .map(item => item.vmName),
      brokers: all
        .filter(item => item.roles.includes('kafka-broker'))
        .map(item => item.vmName),
      controllers: all
        .filter(item => item.roles.includes('kafka-controller'))
        .map(item => item.vmName)
    };
  });

  readonly validationItems = computed<ValidationItem[]>(() => {
    const items: ValidationItem[] = [];

    if (!this.infrastructureReady()) {
      items.push({
        label: 'Infrastructure',
        level: 'error',
        message:
          'Aucune infrastructure valide n’a été trouvée. Revenez à la page Infrastructure.'
      });
      return items;
    }

    if (!this.hadoopEnabled && !this.sparkEnabled && !this.kafkaEnabled) {
      items.push({
        label: 'Plateformes activées',
        level: 'error',
        message: 'Activez au moins une plateforme Big Data.'
      });
    } else {
      items.push({
        label: 'Plateformes activées',
        level: 'ok',
        message: `Plateformes sélectionnées : ${
          [
            this.hadoopEnabled ? 'Hadoop' : '',
            this.sparkEnabled ? `Spark (${this.sparkModeLabel()})` : '',
            this.kafkaEnabled ? `Kafka (${this.kafkaModeLabel()})` : ''
          ]
            .filter(Boolean)
            .join(', ') || 'Aucune'
        }`
      });
    }

    if (this.hadoopEnabled) {
      if (this.hadoopMode === 'standard') {
        const namenodes = this.countRole('namenode');
        const datanodes = this.countRole('datanode');
        const rms = this.countRole('resourcemanager');
        const nms = this.countRole('nodemanager');

        items.push({
          label: 'Hadoop Standard - NameNode',
          level: namenodes === 1 ? 'ok' : 'error',
          message:
            namenodes === 1
              ? 'Exactement 1 NameNode défini.'
              : `NameNode invalide : ${namenodes} défini(s), 1 requis.`
        });

        items.push({
          label: 'Hadoop Standard - DataNode',
          level: datanodes >= 1 ? 'ok' : 'error',
          message:
            datanodes >= 1
              ? `${datanodes} DataNode(s) défini(s).`
              : 'Au moins 1 DataNode est requis.'
        });

        items.push({
          label: 'Hadoop Standard - ResourceManager',
          level: rms === 1 ? 'ok' : 'error',
          message:
            rms === 1
              ? 'Exactement 1 ResourceManager défini.'
              : `ResourceManager invalide : ${rms} défini(s), 1 requis.`
        });

        items.push({
          label: 'Hadoop Standard - NodeManager',
          level: nms >= 1 ? 'ok' : 'error',
          message:
            nms >= 1
              ? `${nms} NodeManager(s) défini(s).`
              : 'Au moins 1 NodeManager est requis.'
        });
      } else {
        const active = this.countRole('active-namenode');
        const standby = this.countRole('standby-namenode');
        const journalnodes = this.countRole('journalnode');
        const datanodes = this.countRole('datanode');
        const rms = this.countRole('resourcemanager');
        const nms = this.countRole('nodemanager');

        items.push({
          label: 'Hadoop HA - Active NameNode',
          level: active === 1 ? 'ok' : 'error',
          message:
            active === 1
              ? '1 Active NameNode défini.'
              : `Active NameNode invalide : ${active} défini(s), 1 requis.`
        });

        items.push({
          label: 'Hadoop HA - Standby NameNode',
          level: standby === 1 ? 'ok' : 'error',
          message:
            standby === 1
              ? '1 Standby NameNode défini.'
              : `Standby NameNode invalide : ${standby} défini(s), 1 requis.`
        });

        const activeVm = this.findVmNameByRole('active-namenode');
        const standbyVm = this.findVmNameByRole('standby-namenode');

        items.push({
          label: 'Hadoop HA - séparation des masters',
          level:
            activeVm !== null &&
            standbyVm !== null &&
            activeVm !== standbyVm
              ? 'ok'
              : 'error',
          message:
            activeVm !== null &&
            standbyVm !== null &&
            activeVm !== standbyVm
              ? 'Les deux NameNodes sont sur des VM différentes.'
              : 'Les NameNodes HA doivent être placés sur deux VM différentes.'
        });

        items.push({
          label: 'Hadoop HA - JournalNode',
          level: journalnodes >= 3 ? 'ok' : 'error',
          message:
            journalnodes >= 3
              ? `${journalnodes} JournalNode(s) définis.`
              : 'Au moins 3 JournalNodes sont requis pour Hadoop HA.'
        });

        items.push({
          label: 'Hadoop HA - DataNode',
          level: datanodes >= 1 ? 'ok' : 'error',
          message:
            datanodes >= 1
              ? `${datanodes} DataNode(s) défini(s).`
              : 'Au moins 1 DataNode est requis.'
        });

        items.push({
          label: 'Hadoop HA - ResourceManager',
          level: rms === 1 ? 'ok' : 'error',
          message:
            rms === 1
              ? '1 ResourceManager défini.'
              : `ResourceManager invalide : ${rms} défini(s), 1 requis.`
        });

        items.push({
          label: 'Hadoop HA - NodeManager',
          level: nms >= 1 ? 'ok' : 'error',
          message:
            nms >= 1
              ? `${nms} NodeManager(s) définis.`
              : 'Au moins 1 NodeManager est requis.'
        });
      }
    }

    if (this.sparkEnabled) {
      if (this.sparkMode === 'standalone') {
        const sparkMasters = this.countRole('spark-master');
        const sparkWorkers = this.countRole('spark-worker');

        items.push({
          label: 'Spark Standalone - Master',
          level: sparkMasters === 1 ? 'ok' : 'error',
          message:
            sparkMasters === 1
              ? 'Exactement 1 Spark Master défini.'
              : `Spark Master invalide : ${sparkMasters} défini(s), 1 requis.`
        });

        items.push({
          label: 'Spark Standalone - Worker',
          level: sparkWorkers >= 1 ? 'ok' : 'error',
          message:
            sparkWorkers >= 1
              ? `${sparkWorkers} Spark Worker(s) défini(s).`
              : 'Au moins 1 Spark Worker est requis.'
        });
      }

      if (this.sparkMode === 'yarn') {
        items.push({
          label: 'Spark on YARN - Hadoop requis',
          level: this.hadoopEnabled ? 'ok' : 'error',
          message: this.hadoopEnabled
            ? 'Hadoop est activé pour supporter Spark on YARN.'
            : 'Spark on YARN nécessite Hadoop activé.'
        });

        const rms = this.countRole('resourcemanager');
        const nms = this.countRole('nodemanager');

        items.push({
          label: 'Spark on YARN - ResourceManager',
          level: rms >= 1 ? 'ok' : 'error',
          message:
            rms >= 1
              ? `${rms} ResourceManager défini(s).`
              : 'Spark on YARN nécessite au moins 1 ResourceManager.'
        });

        items.push({
          label: 'Spark on YARN - NodeManager',
          level: nms >= 1 ? 'ok' : 'error',
          message:
            nms >= 1
              ? `${nms} NodeManager(s) défini(s).`
              : 'Spark on YARN nécessite au moins 1 NodeManager.'
        });

        items.push({
          label: 'Spark on YARN - affichage',
          level: 'ok',
          message:
            'Spark est affiché sur les VM sans rôles Master/Worker dédiés.'
        });
      }

      if (this.sparkMode === 'ha') {
        items.push({
          label: 'Spark on Hadoop HA - Hadoop requis',
          level: this.hadoopEnabled ? 'ok' : 'error',
          message: this.hadoopEnabled
            ? 'Hadoop est activé pour supporter Spark sur cluster HA.'
            : 'Spark sur Hadoop HA nécessite Hadoop activé.'
        });

        items.push({
          label: 'Spark on Hadoop HA - mode Hadoop',
          level: this.hadoopMode === 'ha' ? 'ok' : 'error',
          message:
            this.hadoopMode === 'ha'
              ? 'Le cluster Hadoop est en mode HA.'
              : 'Spark on Hadoop HA nécessite un Hadoop en mode HA.'
        });

        items.push({
          label: 'Spark on Hadoop HA - affichage',
          level: 'ok',
          message:
            'Spark est affiché sur les VM sans rôles Spark standalone dédiés.'
        });
      }
    }

    if (this.kafkaEnabled) {
      if (this.kafkaMode === 'combined') {
        const kafkaNodes = this.countRole('kafka-node');

        items.push({
          label: 'Kafka combiné - nœuds Kafka',
          level: kafkaNodes >= 1 ? 'ok' : 'error',
          message:
            kafkaNodes >= 1
              ? `${kafkaNodes} nœud(x) Kafka combiné(s) défini(s).`
              : 'Au moins 1 nœud Kafka combiné est requis.'
        });

        items.push({
          label: 'Kafka combiné - recommandation quorum',
          level: kafkaNodes >= 3 ? 'ok' : 'warning',
          message:
            kafkaNodes >= 3
              ? 'Configuration recommandée atteinte : 3 nœuds ou plus.'
              : 'Pour un cluster KRaft plus propre, 3 nœuds Kafka combinés sont recommandés.'
        });
      }

      if (this.kafkaMode === 'separated') {
        const brokers = this.countRole('kafka-broker');
        const controllers = this.countRole('kafka-controller');

        items.push({
          label: 'Kafka séparé - brokers',
          level: brokers >= 1 ? 'ok' : 'error',
          message:
            brokers >= 1
              ? `${brokers} broker(s) Kafka défini(s).`
              : 'Au moins 1 broker Kafka est requis.'
        });

        items.push({
          label: 'Kafka séparé - controllers',
          level: controllers >= 1 ? 'ok' : 'error',
          message:
            controllers >= 1
              ? `${controllers} controller(s) Kafka défini(s).`
              : 'Au moins 1 controller Kafka est requis.'
        });

        items.push({
          label: 'Kafka séparé - recommandation controllers',
          level: controllers >= 3 ? 'ok' : 'warning',
          message:
            controllers >= 3
              ? '3 controllers ou plus : bon quorum KRaft.'
              : '3 controllers sont recommandés pour un quorum KRaft plus robuste.'
        });
      }
    }

    return items;
  });

  readonly errorCount = computed(
    () => this.validationItems().filter(item => item.level === 'error').length
  );

  readonly warningCount = computed(
    () => this.validationItems().filter(item => item.level === 'warning').length
  );

  readonly isServicesValid = computed(() => this.errorCount() === 0);

  constructor(
    private infrastructureSession: InfrastructureSessionService,
    private servicesSession: ServicesSessionService,
    private servicesApi: ServicesApiService,
    private router: Router
  ) {}

  ngOnInit(): void {
    const infra = this.infrastructureSession.load();

    if (!infra) {
      return;
    }

    this.clusterName = infra.clusterName;
    this.networkMode = infra.networkMode;
    this.box = infra.box;
    this.osProfile = infra.osProfile;
    this.vms.set(infra.vms);

    const saved = this.servicesSession.load();

    if (saved) {
      this.hadoopMode = saved.hadoopMode;
      this.sparkMode = saved.sparkMode;
      this.kafkaMode = saved.kafkaMode ?? 'combined';
      this.assignments.set(this.rebuildAssignments(infra.vms, saved.assignments));

      const currentRoles = this.assignments().flatMap(item => item.roles);

      this.hadoopEnabled = currentRoles.some(role =>
        this.hadoopRoles.includes(role as HadoopServiceRole)
      );

      this.sparkEnabled =
        this.sparkMode === 'yarn' ||
        this.sparkMode === 'ha' ||
        currentRoles.some(role => this.sparkRoles.includes(role as SparkServiceRole));

      this.kafkaEnabled = currentRoles.some(role =>
        this.kafkaRoles.includes(role as KafkaServiceRole)
      );
    } else {
      this.assignments.set(
        infra.vms.map((vm, index) => ({
          vmName: vm.name,
          roles:
            index === 0
              ? (['namenode', 'resourcemanager'] as ServiceRole[])
              : (['datanode', 'nodemanager'] as ServiceRole[])
        }))
      );

      this.hadoopEnabled = true;
      this.sparkEnabled = false;
      this.kafkaEnabled = false;
      this.sparkMode = 'standalone';
      this.kafkaMode = 'combined';
    }
  }

  togglePlatform(platform: 'hadoop' | 'spark' | 'kafka'): void {
    if (platform === 'hadoop') {
      this.hadoopEnabled = !this.hadoopEnabled;

      if (!this.hadoopEnabled) {
        this.removeRolesByList(this.hadoopRoles);
      } else if (!this.hasAnyHadoopRole()) {
        this.applyDefaultHadoopAssignments();
      }
    }

    if (platform === 'spark') {
      this.sparkEnabled = !this.sparkEnabled;

      if (!this.sparkEnabled) {
        this.removeRolesByList(this.sparkRoles);
        this.sparkMode = 'standalone';
      } else {
        if (this.sparkMode === 'standalone' && !this.hasAnySparkRole()) {
          this.applyDefaultSparkAssignments();
        }
      }
    }

    if (platform === 'kafka') {
      this.kafkaEnabled = !this.kafkaEnabled;

      if (!this.kafkaEnabled) {
        this.removeRolesByList(this.kafkaRoles);
      } else if (!this.hasAnyKafkaRole()) {
        this.applyDefaultKafkaAssignments();
      }
    }

    this.persistDraft();
  }

  setHadoopMode(mode: HadoopMode): void {
    this.hadoopMode = mode;

    if (this.hadoopEnabled) {
      this.removeRolesByList(this.hadoopRoles);
      this.applyDefaultHadoopAssignments();
    }

    this.persistDraft();
  }

  setSparkMode(mode: SparkMode): void {
    this.sparkMode = mode;
    this.removeRolesByList(this.sparkRoles);

    if (this.sparkEnabled && mode === 'standalone' && !this.hasAnySparkRole()) {
      this.applyDefaultSparkAssignments();
    }

    this.persistDraft();
  }

  setKafkaMode(mode: KafkaMode): void {
    this.kafkaMode = mode;

    if (this.kafkaEnabled) {
      this.removeRolesByList(this.kafkaRoles);
      this.applyDefaultKafkaAssignments();
    }

    this.persistDraft();
  }

  hasRole(
    vmName: string,
    stack: 'hadoop' | 'spark' | 'kafka',
    role: ServiceRole
  ): boolean {
    const assignment = this.assignments().find(item => item.vmName === vmName);
    if (!assignment) {
      return false;
    }

    return assignment.roles.includes(role);
  }

  toggleRole(
    vmName: string,
    stack: 'hadoop' | 'spark' | 'kafka',
    role: ServiceRole
  ): void {
    if (stack === 'spark' && this.sparkMode !== 'standalone') {
      return;
    }

    let updated = this.assignments().map(item => ({
      ...item,
      roles: [...item.roles]
    }));

    if (stack === 'hadoop') {
      const uniqueHadoopRoles: ServiceRole[] =
        this.hadoopMode === 'ha'
          ? ['active-namenode', 'standby-namenode', 'resourcemanager']
          : ['namenode', 'resourcemanager'];

      if (uniqueHadoopRoles.includes(role)) {
        updated = updated.map(item => ({
          ...item,
          roles:
            item.vmName === vmName
              ? item.roles
              : item.roles.filter(r => r !== role)
        }));
      }
    }

    if (stack === 'spark') {
      const uniqueSparkRoles: ServiceRole[] = ['spark-master'];

      if (uniqueSparkRoles.includes(role)) {
        updated = updated.map(item => ({
          ...item,
          roles:
            item.vmName === vmName
              ? item.roles
              : item.roles.filter(r => r !== role)
        }));
      }
    }

    if (stack === 'kafka') {
      if (this.kafkaMode === 'combined') {
        updated = updated.map(item => {
          if (item.vmName !== vmName) {
            return item;
          }

          const exists = item.roles.includes('kafka-node');
          const cleaned = item.roles.filter(
            r => r !== 'kafka-node' && r !== 'kafka-broker' && r !== 'kafka-controller'
          );

          return {
            ...item,
            roles: exists ? cleaned : [...cleaned, 'kafka-node']
          };
        });

        this.assignments.set(updated);
        this.persistDraft();
        return;
      }

      const kafkaUniqueSeparatedRoles: ServiceRole[] = [];

      if (kafkaUniqueSeparatedRoles.includes(role)) {
        updated = updated.map(item => ({
          ...item,
          roles:
            item.vmName === vmName
              ? item.roles
              : item.roles.filter(r => r !== role)
        }));
      }
    }

    updated = updated.map(item => {
      if (item.vmName !== vmName) {
        return item;
      }

      const exists = item.roles.includes(role);
      const nextRoles = exists
        ? item.roles.filter(r => r !== role)
        : [...item.roles, role];

      return { ...item, roles: nextRoles };
    });

    this.assignments.set(updated);
    this.persistDraft();
  }

  validationBadgeClass(level: ValidationLevel): string {
    if (level === 'ok') return 'ok';
    if (level === 'warning') return 'warning';
    return 'error';
  }

  saveDraft(): void {
    this.persistDraft();
  }

  goToValidation(): void {
    this.persistDraft();
    this.backendErrors.set([]);
    this.backendWarnings.set([]);
    this.backendSuggestions.set([]);

    if (!this.isServicesValid()) {
      return;
    }

    const payload = {
      platforms: {
        hadoop: this.hadoopEnabled,
        spark: this.sparkEnabled,
        kafka: this.kafkaEnabled
      },
      hadoopMode: this.hadoopMode,
      sparkMode: this.sparkMode,
      kafkaMode: this.kafkaMode,
      vms: this.vms().map(vm => ({
        id: vm.id,
        name: vm.name,
        privateIp: vm.privateIp,
        cpu: vm.cpu,
        ram: vm.ram,
        disk: vm.disk
      })),
      assignments: this.assignments()
    };

    this.loading.set(true);

    this.servicesApi
      .validateServices(payload)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: response => this.handleBackendValidation(response),
        error: err => this.handleBackendError(err)
      });
  }

  private handleBackendValidation(response: ServicesValidateResponse): void {
    this.backendErrors.set(response.errors || []);
    this.backendWarnings.set(response.warnings || []);
    this.backendSuggestions.set(response.suggestions || []);

    if (!response.ok) {
      return;
    }

    if (response.draft) {
      this.servicesSession.save({
        hadoopMode: response.draft.hadoopMode,
        sparkMode: response.draft.sparkMode,
        kafkaMode: response.draft.kafkaMode ?? this.kafkaMode,
        assignments: response.draft.assignments
      } as ServicesDraft);
    }

    this.router.navigate(['/app/validation']);
  }

  private handleBackendError(err: unknown): void {
    let errors = ['Impossible de joindre le backend de validation des services.'];
    let warnings: string[] = [];
    let suggestions = [
      'Vérifiez que Flask est lancé.',
      'Vérifiez que la route POST /api/services/validate existe.',
      'Vérifiez le terminal backend et la console du navigateur.'
    ];

    if (typeof err === 'object' && err !== null && 'error' in err) {
      const payload = (err as {
        error?: {
          error?: string;
          errors?: string[];
          warnings?: string[];
          suggestions?: string[];
        };
      }).error;

      if (payload?.errors?.length) {
        errors = payload.errors;
      } else if (payload?.error) {
        errors = [payload.error];
      }

      if (payload?.warnings?.length) {
        warnings = payload.warnings;
      }

      if (payload?.suggestions?.length) {
        suggestions = payload.suggestions;
      }
    }

    this.backendErrors.set(errors);
    this.backendWarnings.set(warnings);
    this.backendSuggestions.set(suggestions);
  }

  private persistDraft(): void {
    const draft: ServicesDraft = {
      hadoopMode: this.hadoopMode,
      sparkMode: this.sparkMode,
      kafkaMode: this.kafkaMode,
      assignments: this.assignments() as VmServiceAssignment[]
    };

    this.servicesSession.save(draft);
  }

  private rebuildAssignments(
    vms: VmDraft[],
    saved: VmServiceAssignment[]
  ): UiVmServiceAssignment[] {
    return vms.map((vm, index) => {
      const existing = saved.find(item => item.vmName === vm.name);

      if (existing) {
        return {
          vmName: existing.vmName,
          roles: [...existing.roles]
        };
      }

      return {
        vmName: vm.name,
        roles:
          index === 0
            ? (['namenode', 'resourcemanager'] as ServiceRole[])
            : (['datanode', 'nodemanager'] as ServiceRole[])
      };
    });
  }

  private countRole(role: ServiceRole): number {
    return this.assignments().filter(item => item.roles.includes(role)).length;
  }

  private findVmNameByRole(role: ServiceRole): string | null {
    const found = this.assignments().find(item => item.roles.includes(role));
    return found ? found.vmName : null;
  }

  private hasAnyHadoopRole(): boolean {
    return this.assignments().some(item =>
      item.roles.some(role => this.hadoopRoles.includes(role as HadoopServiceRole))
    );
  }

  private hasAnySparkRole(): boolean {
    return this.assignments().some(item =>
      item.roles.some(role => this.sparkRoles.includes(role as SparkServiceRole))
    );
  }

  private hasAnyKafkaRole(): boolean {
    return this.assignments().some(item =>
      item.roles.some(role => this.kafkaRoles.includes(role as KafkaServiceRole))
    );
  }

  private removeRolesByList(rolesToRemove: ServiceRole[]): void {
    this.assignments.update(list =>
      list.map(item => ({
        ...item,
        roles: item.roles.filter(role => !rolesToRemove.includes(role))
      }))
    );
  }

  private applyDefaultHadoopAssignments(): void {
    this.assignments.update(list =>
      list.map((item, index) => {
        const preservedRoles = item.roles.filter(
          role => !this.hadoopRoles.includes(role as HadoopServiceRole)
        );

        let defaultHadoopRoles: ServiceRole[] = [];

        if (this.hadoopMode === 'standard') {
          defaultHadoopRoles =
            index === 0
              ? ['namenode', 'resourcemanager']
              : ['datanode', 'nodemanager'];
        } else {
          if (index === 0) {
            defaultHadoopRoles = ['active-namenode', 'resourcemanager', 'journalnode'];
          } else if (index === 1) {
            defaultHadoopRoles = ['standby-namenode', 'datanode', 'nodemanager', 'journalnode'];
          } else {
            defaultHadoopRoles = ['datanode', 'nodemanager', 'journalnode'];
          }
        }

        return {
          ...item,
          roles: [...preservedRoles, ...defaultHadoopRoles]
        };
      })
    );
  }

  private applyDefaultSparkAssignments(): void {
    this.assignments.update(list =>
      list.map((item, index) => {
        const preservedRoles = item.roles.filter(
          role => !this.sparkRoles.includes(role as SparkServiceRole)
        );

        const defaultSparkRoles: ServiceRole[] =
          index === 0 ? ['spark-master'] : ['spark-worker'];

        return {
          ...item,
          roles: [...preservedRoles, ...defaultSparkRoles]
        };
      })
    );
  }

  private applyDefaultKafkaAssignments(): void {
    this.assignments.update(list =>
      list.map((item, index) => {
        const preservedRoles = item.roles.filter(
          role => !this.kafkaRoles.includes(role as KafkaServiceRole)
        );

        let defaultKafkaRoles: ServiceRole[] = [];

        if (this.kafkaMode === 'combined') {
          defaultKafkaRoles = ['kafka-node'];
        } else {
          if (index === 0) {
            defaultKafkaRoles = ['kafka-controller'];
          } else {
            defaultKafkaRoles = ['kafka-broker'];
          }
        }

        return {
          ...item,
          roles: [...preservedRoles, ...defaultKafkaRoles]
        };
      })
    );
  }
}