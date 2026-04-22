export type MonitoringVmStatus =
  | 'not_created'
  | 'stopped'
  | 'running'
  | 'provisioning'
  | 'error';

export type MonitoringDeployStatus =
  | 'not_deployed'
  | 'deployed'
  | 'deploying'
  | 'provisioning'
  | 'detected'
  | 'error';

export interface AdvancedMonitoringClusterInfo {
  clusterName: string;
  masterIp: string;
  networkPrefix: string;
  networkMode: string;
  detectedNodes: number;
  detectedPlatforms: string[];
}

export interface AdvancedMonitoringVmConfig {
  name: string;
  hostname: string;
  ip: string;
  privateIp?: string;
  ipAddress?: string;
  cpu: number;
  ramGb: number;
  diskGb: number;
  networkMode: string;
  osProfile: string;
  box: string;
}

export interface AdvancedMonitoringStack {
  prometheus: boolean;
  grafana: boolean;
  nodeExporter: boolean;
  jmxExporter: boolean;
  alertmanager: boolean;
}

export interface AdvancedMonitoringAlerting {
  enabled: boolean;
  slackEnabled: boolean;
  slackWebhook: string;
  slackChannel: string;
  emailEnabled: boolean;
  smtpHost: string;
  smtpPort: number;
  emailFrom: string;
  emailTo: string;
}

export interface AdvancedMonitoringPrometheusConfig {
  scrapeInterval: string;
  evaluationInterval: string;
  retentionTime: string;
}

export interface AdvancedMonitoringTargets {
  nodeExporter: string[];
  jmx: string[];
}

export interface AdvancedMonitoringUrls {
  prometheus: string;
  grafana: string;
  alertmanager: string;
}

export interface AdvancedMonitoringDeployLog {
  timestamp?: string;
  level?: 'info' | 'warning' | 'error' | 'success';
  step?: string;
  message: string;
}

export interface AdvancedMonitoringDeployStep {
  key?: string;
  label?: string;
  status?: 'done' | 'running' | 'success' | 'warning' | 'error' | 'unknown';
  code?: number;
  stdout?: string;
  stderr?: string;
}

export interface AdvancedMonitoringUiState {
  vmExists?: boolean;
  showDeployForm?: boolean;
  showMonitoringDetails?: boolean;
  canDeploy?: boolean;
  canStart?: boolean;
  canStop?: boolean;
}

export interface AdvancedMonitoringConfig {
  enabled: boolean;
  status: MonitoringDeployStatus;
  vmStatus: MonitoringVmStatus;
  mode: string;
  monitoringVm: AdvancedMonitoringVmConfig;
  stack: AdvancedMonitoringStack;
  alerting: AdvancedMonitoringAlerting;
  prometheus: AdvancedMonitoringPrometheusConfig;
  targets: AdvancedMonitoringTargets;
  urls: AdvancedMonitoringUrls;
  createdAt: string;
  updatedAt: string;
  deploymentLogs?: AdvancedMonitoringDeployLog[];
  deploymentSteps?: AdvancedMonitoringDeployStep[];
}

export interface AdvancedMonitoringLiveMetrics {
  prometheusTargetsUp?: number;
  nodeExporterTargets?: number;
  jmxTargets?: number;
  lastRefreshAt?: string;

  cpu?: number;
  ram?: number;
  disk?: number;
  targetsUp?: number;
  alertsFiring?: number;
  exportersUp?: number;
}

export interface AdvancedMonitoringPageData {
  clusterId: string;
  clusterInfo: AdvancedMonitoringClusterInfo;
  monitoring: AdvancedMonitoringConfig;
  liveMetrics: AdvancedMonitoringLiveMetrics;
  uiState?: AdvancedMonitoringUiState;
  logs?: AdvancedMonitoringDeployLog[];
  steps?: AdvancedMonitoringDeployStep[];
}

export interface AdvancedMonitoringActionResponse {
  success: boolean;
  message: string;
  clusterId?: string;
  monitoring?: AdvancedMonitoringConfig;
  uiState?: AdvancedMonitoringUiState;
  logs?: AdvancedMonitoringDeployLog[];
  steps?: AdvancedMonitoringDeployStep[];
  result?: {
    stdout?: string;
    stderr?: string;
    code?: number;
  };
  data?: any;
}