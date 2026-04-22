import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  const token = sessionStorage.getItem('accessToken');

  const authReq = token
    ? req.clone({
        setHeaders: {
          Authorization: `Bearer ${token}`
        }
      })
    : req;

  return next(authReq).pipe(
    catchError((error) => {
      if (error?.status === 401) {
        sessionStorage.removeItem('accessToken');
        sessionStorage.removeItem('user');
        sessionStorage.removeItem('pfa_ssh_session');
        sessionStorage.removeItem('pfa_host_session');
        sessionStorage.removeItem('pfa_infra_session');
        sessionStorage.removeItem('pfa_services_session');
        sessionStorage.removeItem('pfa_deployment_session');
        sessionStorage.removeItem('currentClusterId');

        router.navigate(['/login'], { replaceUrl: true });
      }

      return throwError(() => error);
    })
  );
};

