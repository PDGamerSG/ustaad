"""Signals the bridge reads, named after the COVESA Vehicle Signal Specification 6.1."""

ENGINE = "Vehicle.Powertrain.CombustionEngine"
BATTERY = "Vehicle.Powertrain.TractionBattery"

SPEED = "Vehicle.Speed"
RPM = f"{ENGINE}.Speed"
COOLANT = f"{ENGINE}.EngineCoolant.Temperature"
THROTTLE = f"{ENGINE}.TPS"
INTAKE_PRESSURE = f"{ENGINE}.MAP"
VOLTAGE = "Vehicle.LowVoltageBattery.CurrentVoltage"
DTC_LIST = "Vehicle.Diagnostics.DTCList"

WHEELS = [
    f"Vehicle.Chassis.Axle.{row}.Wheel.{side}"
    for row in ("Row1", "Row2")
    for side in ("Left", "Right")
]

ALL = [
    SPEED,
    RPM,
    COOLANT,
    f"{ENGINE}.EngineCoolant.Level",
    f"{ENGINE}.EngineOil.PressureStatus",
    THROTTLE,
    INTAKE_PRESSURE,
    VOLTAGE,
    f"{BATTERY}.CellVoltage.Min",
    f"{BATTERY}.CellVoltage.Max",
    *(f"{wheel}.Brake.PadWear" for wheel in WHEELS),
    *(f"{wheel}.Tire.IsPressureLow" for wheel in WHEELS),
]
