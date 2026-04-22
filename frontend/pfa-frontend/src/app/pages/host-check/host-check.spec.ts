import { ComponentFixture, TestBed } from '@angular/core/testing';

import { HostCheck } from './host-check';

describe('HostCheck', () => {
  let component: HostCheck;
  let fixture: ComponentFixture<HostCheck>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HostCheck]
    })
    .compileComponents();

    fixture = TestBed.createComponent(HostCheck);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
