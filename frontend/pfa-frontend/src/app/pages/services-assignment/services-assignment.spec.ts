import { ComponentFixture, TestBed } from '@angular/core/testing';

import { ServicesAssignment } from './services-assignment';

describe('ServicesAssignment', () => {
  let component: ServicesAssignment;
  let fixture: ComponentFixture<ServicesAssignment>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ServicesAssignment]
    })
    .compileComponents();

    fixture = TestBed.createComponent(ServicesAssignment);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
