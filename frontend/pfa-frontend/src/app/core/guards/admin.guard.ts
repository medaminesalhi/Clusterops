import { CanActivateFn, Router } from '@angular/router';
import { inject } from '@angular/core';

export const adminGuard: CanActivateFn = () => {
  const router = inject(Router);

  const token = sessionStorage.getItem('accessToken');
  const rawUser = sessionStorage.getItem('user');

  if (!token || !rawUser) {
    router.navigate(['/login'], { replaceUrl: true });
    return false;
  }

  try {
    const user = JSON.parse(rawUser);

    if (user?.role === 'admin') {
      return true;
    }

    router.navigate(['/app/dashboard'], { replaceUrl: true });
    return false;
  } catch {
    router.navigate(['/login'], { replaceUrl: true });
    return false;
  }
};