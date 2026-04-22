import { Routes } from '@angular/router';

import { authGuard } from './core/guards/auth.guard';
import { adminGuard } from './core/guards/admin.guard';

import { LandingComponent } from './pages/landing/landing';
import { RegisterComponent } from './pages/register/register';
import { LoginComponent } from './pages/login/login';

import { MainLayoutComponent } from './layout/main-layout/main-layout';
import { DashboardComponent } from './pages/dashboard/dashboard';
import { SshConnectionComponent } from './pages/ssh-connection/ssh-connection';
import { HostCheckComponent } from './pages/host-check/host-check';
import { InfrastructureComponent } from './pages/infrastructure/infrastructure';
import { ServicesAssignmentComponent } from './pages/services-assignment/services-assignment';
import { ValidationComponent } from './pages/validation/validation';
import { DeploymentComponent } from './pages/deployment/deployment';
import { MonitoringComponent } from './pages/monitoring/monitoring';
import { AdvancedMonitoringComponent } from './pages/advanced-monitoring/advanced-monitoring';
import { AdminDashboardComponent } from './pages/admin-dashboard/admin-dashboard';
import { AdminUsersComponent } from './pages/admin-users/admin-users';
import { AdminClustersComponent } from './pages/admin-clusters/admin-clusters';
import { AdminSupportComponent } from './pages/admin-support/admin-support';

export const routes: Routes = [
  { path: '', component: LandingComponent },

  { path: 'register', component: RegisterComponent },
  { path: 'login', component: LoginComponent },

  // ADMIN
  { path: 'admin', redirectTo: 'admin/dashboard', pathMatch: 'full' },
  { path: 'admin/dashboard', component: AdminDashboardComponent, canActivate: [adminGuard] },
  { path: 'admin/users', component: AdminUsersComponent, canActivate: [adminGuard] },
  { path: 'admin/approvals', redirectTo: 'admin/users' },
  { path: 'admin/clusters', component: AdminClustersComponent, canActivate: [adminGuard] },
  { path: 'admin/deployments', redirectTo: 'admin/dashboard' },
  { path: 'admin/monitoring', redirectTo: 'admin/dashboard' },
  { path: 'admin/logs', redirectTo: 'admin/dashboard' },
  { path: 'admin/support', component: AdminSupportComponent, canActivate: [adminGuard] },

  // APP UTILISATEUR
  {
    path: 'app',
    component: MainLayoutComponent,
    canActivate: [authGuard],
    children: [
      { path: 'dashboard', component: DashboardComponent },
      { path: 'ssh', component: SshConnectionComponent },
      { path: 'host-check', component: HostCheckComponent },
      { path: 'infrastructure', component: InfrastructureComponent },
      { path: 'services', component: ServicesAssignmentComponent },
      { path: 'validation', component: ValidationComponent },
      { path: 'deployment', component: DeploymentComponent },

      { path: 'monitoring', component: MonitoringComponent },
      { path: 'monitoring/:clusterId', component: MonitoringComponent },

      { path: 'advanced-monitoring', component: AdvancedMonitoringComponent },
      { path: 'advanced-monitoring/:clusterId', component: AdvancedMonitoringComponent },

      { path: '', redirectTo: 'dashboard', pathMatch: 'full' }
    ]
  },

  { path: '**', redirectTo: '' }
];