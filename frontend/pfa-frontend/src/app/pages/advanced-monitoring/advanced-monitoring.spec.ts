import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AdvancedMonitoringComponent } from './advanced-monitoring';

describe('AdvancedMonitoringComponent', () => {
  let component: AdvancedMonitoringComponent;
  let fixture: ComponentFixture<AdvancedMonitoringComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AdvancedMonitoringComponent]
    }).compileComponents();

    fixture = TestBed.createComponent(AdvancedMonitoringComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});