import { Injectable } from '@angular/core';

export type HadoopMode = 'standard' | 'ha';
export type SparkMode = 'standalone' | 'yarn' | 'ha';
export type KafkaMode = 'combined' | 'separated';

export type HadoopServiceRole =
  | 'namenode'
  | 'active-namenode'
  | 'standby-namenode'
  | 'journalnode'
  | 'datanode'
  | 'resourcemanager'
  | 'nodemanager';

export type SparkServiceRole =
  | 'spark-master'
  | 'spark-worker';

export type KafkaServiceRole =
  | 'kafka-node'
  | 'kafka-broker'
  | 'kafka-controller';

export type ServiceRole =
  | HadoopServiceRole
  | SparkServiceRole
  | KafkaServiceRole;

export interface VmServiceAssignment {
  vmName: string;
  roles: ServiceRole[];
}

export interface ServicesDraft {
  hadoopMode: HadoopMode;
  sparkMode: SparkMode;
  kafkaMode: KafkaMode;
  assignments: VmServiceAssignment[];
}

@Injectable({
  providedIn: 'root'
})
export class ServicesSessionService {
  private readonly storageKey = 'pfa_services_draft';

  save(draft: ServicesDraft): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(draft));
  }

  load(): ServicesDraft | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      const parsed = JSON.parse(raw) as Partial<ServicesDraft>;

      return {
        hadoopMode: parsed.hadoopMode === 'ha' ? 'ha' : 'standard',
        sparkMode:
          parsed.sparkMode === 'yarn'
            ? 'yarn'
            : parsed.sparkMode === 'ha'
            ? 'ha'
            : 'standalone',
        kafkaMode:
          parsed.kafkaMode === 'separated'
            ? 'separated'
            : 'combined',
        assignments: Array.isArray(parsed.assignments)
          ? parsed.assignments.map(item => ({
              vmName: String(item?.vmName ?? ''),
              roles: Array.isArray(item?.roles)
                ? item.roles.filter((role): role is ServiceRole =>
                    typeof role === 'string' &&
                    [
                      'namenode',
                      'active-namenode',
                      'standby-namenode',
                      'journalnode',
                      'datanode',
                      'resourcemanager',
                      'nodemanager',
                      'spark-master',
                      'spark-worker',
                      'kafka-node',
                      'kafka-broker',
                      'kafka-controller'
                    ].includes(role)
                  )
                : []
            }))
          : []
      };
    } catch {
      return null;
    }
  }

  clear(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}