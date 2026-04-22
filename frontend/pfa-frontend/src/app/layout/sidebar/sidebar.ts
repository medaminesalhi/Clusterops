import { Component } from '@angular/core';
import { Router, RouterLink, RouterLinkActive } from '@angular/router';

@Component({
  selector: 'app-sidebar',
  standalone: true,
  imports: [RouterLink, RouterLinkActive],
  templateUrl: './sidebar.html',
  styleUrls: ['./sidebar.css']
})
export class SidebarComponent {
  menuItems = [
    { label: 'Dashboard', route: '/app/dashboard' },
    { label: 'Connexion SSH', route: '/app/ssh' },
    { label: 'Vérification hôte', route: '/app/host-check' },
    { label: 'Infrastructure', route: '/app/infrastructure' },
    { label: 'Services Big Data', route: '/app/services' },
    { label: 'Validation', route: '/app/validation' },
    { label: 'Déploiement', route: '/app/deployment' },
    { label: 'Healthcare', route: '/app/monitoring' },
    { label: 'Monitoring-advanced', route: '/app/advanced-monitoring' }
  ];

  constructor(private router: Router) {}

  logout(): void {
    localStorage.removeItem('token');
    sessionStorage.removeItem('token');
    sessionStorage.removeItem('user');
    this.router.navigateByUrl('/login');
  }
}