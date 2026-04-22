export interface AdminDashboardUserStats {
  total: number;
  pending: number;
  approved: number;
  suspended: number;
}

export interface AdminDashboardClusterStats {
  total: number;
  active: number;
  error: number;
  monitoringEnabled: number;
}

export interface AdminDashboardDeploymentStats {
  total: number;
  running: number;
  success: number;
  error: number;
}

export interface AdminDashboardSupportStats {
  total: number;
  open: number;
  resolved: number;
}

export interface AdminDashboardSummary {
  users: AdminDashboardUserStats;
  clusters: AdminDashboardClusterStats;
  deployments: AdminDashboardDeploymentStats;
  support: AdminDashboardSupportStats;
}

export interface AdminRecentActivityItem {
  type: 'cluster' | 'deployment' | 'support';
  title: string;
  subtitle: string;
  status: string;
  timestamp: string;
}

export interface AdminRecentClusterItem {
  id: string;
  name: string;
  ownerId: string;
  ownerLabel: string;
  vmCount: number;
  networkMode: string;
  status: string;
  monitoringEnabled: boolean;
  createdAt: string;
}

export interface AdminRecentDeploymentItem {
  deploymentId: string;
  clusterId: string;
  clusterName: string;
  ownerLabel: string;
  status: string;
  finalError: string;
  createdAt: string;
  updatedAt: string;
  finishedAt: string;
}

export interface AdminRecentTicketItem {
  id: string;
  userId: string;
  userLabel: string;
  subject: string;
  message: string;
  status: string;
  priority: string;
  createdAt: string;
}

export interface AdminQuickAction {
  key: string;
  label: string;
  route: string;
}

export interface AdminDashboardData {
  summary: AdminDashboardSummary;
  recentActivity: AdminRecentActivityItem[];
  recentClusters: AdminRecentClusterItem[];
  recentDeployments: AdminRecentDeploymentItem[];
  recentTickets: AdminRecentTicketItem[];
  quickActions: AdminQuickAction[];
}

export interface AdminDashboardApiResponse {
  success: boolean;
  message: string;
  data: AdminDashboardData;
}