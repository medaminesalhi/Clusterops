import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SshConnection } from './ssh-connection';

describe('SshConnection', () => {
  let component: SshConnection;
  let fixture: ComponentFixture<SshConnection>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SshConnection]
    })
    .compileComponents();

    fixture = TestBed.createComponent(SshConnection);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
