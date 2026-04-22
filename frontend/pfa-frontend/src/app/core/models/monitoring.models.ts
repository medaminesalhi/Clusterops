export type HealthState =
  | 'ok'
  | 'warning'
  | 'error'
  | 'success'
  | 'running'
  | 'down'
  | 'stopped'
  | 'pending'
  | 'unknown';

export type MonitoringMode =
  | 'healthcare'
  | 'basic'
  | 'technical'
  | 'advanced';

export interface MonitoringNode {
  id: string;
  hostname: string;
  ip: string;
  role: string;
  status: HealthState;
  sshReachable: boolean;
  cpuUsage: number;
  memoryUsage: number;
  diskUsage: number;
  uptime: string;
}

export interface MonitoringServiceItem {
  id: string;
  name: string;
  category: string;
  installed: boolean;
  running: boolean;
  status: HealthState;
  port?: number | null;
  url?: string | null;
  message: string;
}

export interface MonitoringEndpoint {
  id: string;
  name: string;
  url: string;
  status: HealthState;
  openable: boolean;
}

export interface MonitoringDiagnosticItem {
  level: 'info' | 'warning' | 'error' | 'success';
  source: string;
  message: string;
  timestamp: string;
}

export interface MonitoringClusterSummary {
  clusterName: string;
  clusterDetected: boolean;
  monitoringMode: MonitoringMode;
  advancedMonitoringEnabled: boolean;
  masterHost: string;
  workerCount: number;
  activeNodes: number;
  deployedServices: string[];
  lastRefresh: string;
}

export interface MonitoringHealthCard {
  title: string;
  value: string;
  status: HealthState;
  subtitle: string;
}

export interface MonitoringMetrics {
  averageCpu: number;
  averageMemory: number;
  averageDisk: number;
  nodesUp: number;
  servicesRunning: number;
}

export interface MonitoringPageData {
  summary: MonitoringClusterSummary;
  healthCards: MonitoringHealthCard[];
  metrics: MonitoringMetrics;
  nodes: MonitoringNode[];
  services: MonitoringServiceItem[];
  endpoints: MonitoringEndpoint[];
  diagnostics: MonitoringDiagnosticItem[];
}