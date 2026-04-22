import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  HadoopMode,
  SparkMode,
  KafkaMode,
  ServiceRole
} from './services-session.service';

export interface ValidationItemDto {
  label: string;
  level: 'ok' | 'warning' | 'error';
  message: string;
  route?: string;
}

export interface ValidationResponse {
  ok: boolean;
  readyToDeploy: boolean;
  summary: string;
  errors: string[];
  warnings: string[];
  validationItems: ValidationItemDto[];
  totals: {
    vmCount: number;
    cpu: number;
    ramMb: number;
    ramGb: number;
    diskGb: number;
  };
  draft?: {
    hadoopMode: HadoopMode;
    sparkMode: SparkMode;
    kafkaMode: KafkaMode;
    assignments: Array<{
      vmName: string;
      roles: ServiceRole[];
    }>;
  };
  topology?: {
    hadoop?: {
      mode: HadoopMode;
      namenodes: string[];
      datanodes: string[];
      journalnodes: string[];
      resourcemanagers: string[];
      nodemagers?: string[];
      nodemanagers: string[];
    };
    spark?: {
      mode: SparkMode;
      masters: string[];
      workers: string[];
      attachedVms: string[];
    };
    kafka?: {
      mode: KafkaMode;
      nodes: string[];
      brokers: string[];
      controllers: string[];
    };
  };
}

@Injectable({
  providedIn: 'root'
})
export class ValidationService {
  private api = 'http://127.0.0.1:5000/api';

  constructor(private http: HttpClient) {}

  validate(payload: unknown): Observable<ValidationResponse> {
    return this.http.post<ValidationResponse>(
      `${this.api}/validation/final`,
      payload
    );
  }
}