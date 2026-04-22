import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, RouterModule } from '@angular/router';

@Component({
  selector: 'app-admin-sidebar',
  standalone: true,
  imports: [CommonModule, RouterModule],
  templateUrl: './admin-sidebar.html',
  styleUrls: ['./admin-sidebar.css']
})
export class AdminSidebarComponent {
  menuItems = [
    { label: 'Dashboard admin', route: '/admin/dashboard' },
    { label: 'Utilisateurs', route: '/admin/users' },
    { label: 'Clusters', route: '/admin/clusters' },
    { label: 'Support', route: '/admin/support' },
    { label: 'Plateforme', route: '/app/dashboard' }
  ];

  constructor(private router: Router) {}

  logout(): void {
    sessionStorage.removeItem('accessToken');
    sessionStorage.removeItem('user');

    sessionStorage.removeItem('pfa_ssh_session');
    sessionStorage.removeItem('pfa_host_session');
    sessionStorage.removeItem('pfa_infra_session');
    sessionStorage.removeItem('pfa_services_session');
    sessionStorage.removeItem('pfa_deployment_session');
    sessionStorage.removeItem('currentClusterId');

    this.router.navigate(['/login'], { replaceUrl: true });
  }
}