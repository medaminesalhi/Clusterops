import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  HadoopMode,
  SparkMode,
  KafkaMode,
  ServiceRole
} from './services-session.service';

export interface ServicesValidatePayload {
  platforms: {
    hadoop: boolean;
    spark: boolean;
    kafka: boolean;
  };
  hadoopMode: HadoopMode;
  sparkMode: SparkMode;
  kafkaMode: KafkaMode;
  vms: Array<{
    id: number;
    name: string;
    privateIp: string;
    cpu: number;
    ram: number;
    disk: number;
  }>;
  assignments: Array<{
    vmName: string;
    roles: ServiceRole[];
  }>;
}

export interface ServicesValidationItem {
  label: string;
  level: 'ok' | 'warning' | 'error';
  message: string;
}

export interface ServicesValidateResponse {
  ok: boolean;
  errors?: string[];
  warnings?: string[];
  suggestions?: string[];
  validationItems?: ServicesValidationItem[];
  draft?: {
    hadoopMode: HadoopMode;
    sparkMode: SparkMode;
    kafkaMode: KafkaMode;
    assignments: Array<{
      vmName: string;
      roles: ServiceRole[];
    }>;
  };
  summary?: {
    hadoop?: {
      mode: string;
      namenodes: string[];
      datanodes: string[];
      journalnodes: string[];
      resourcemanagers: string[];
      nodemanagers: string[];
    };
    spark?: {
      mode?: string;
      masters: string[];
      workers: string[];
      attachedVms?: string[];
    };
    kafka?: {
      mode?: string;
      nodes?: string[];
      brokers: string[];
      controllers: string[];
    };
  };
  error?: string;
}

@Injectable({
  providedIn: 'root'
})
export class ServicesApiService {
  private http = inject(HttpClient);
  private apiBase = 'http://127.0.0.1:5000/api';

  validateServices(payload: ServicesValidatePayload): Observable<ServicesValidateResponse> {
    return this.http.post<ServicesValidateResponse>(
      `${this.apiBase}/services/validate`,
      payload
    );
  }
}