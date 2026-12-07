from datetime import date

from app import catalog, obd, services as svc
from app.models import FuelEntry, ServiceEvent, ServiceItem, ServiceLink, TireMount, TireSet, TireTread


def _item(**kw):
    base = dict(title="Öl", kind="service", interval_km=15000, interval_months=12, base_date=None, base_km=None,
                due_date=None, links=[])
    base.update(kw)
    it = ServiceItem(**{k: v for k, v in base.items() if k != "links"})
    for ev in base["links"]:
        it.links.append(ServiceLink(event=ev))
    return it


REF = date(2026, 12, 7)


def test_add_months_clamps_day():
    assert svc.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert svc.add_months(date(2026, 11, 15), 24) == date(2028, 11, 15)


def test_status_by_km_and_forecast():
    it = _item(base_date=date(2026, 6, 1), base_km=100000)
    st = svc.item_status(it, odo=114500, kpd=50, ref=REF)
    assert st.due_km == 115000 and st.km_left == 500
    assert st.status == "soon"  # voraussichtlich in 10 Tagen
    assert st.forecast_date == date(2026, 12, 17)
    assert st.effective_date == date(2026, 12, 17)  # früher als 01.06.2027
    assert svc.item_status(it, odo=116000, kpd=50, ref=REF).status == "due"
    assert svc.item_status(it, odo=101000, kpd=50, ref=REF).status == "ok"


def test_status_by_months():
    it = _item(interval_km=None, interval_months=24, base_date=date(2024, 12, 20))
    st = svc.item_status(it, odo=None, kpd=None, ref=REF)
    assert st.due_date == date(2026, 12, 20) and st.status == "soon"


def test_fixed_due_date_until_event_after_it():
    it = _item(interval_km=None, interval_months=24, due_date=date(2027, 3, 1))
    st = svc.item_status(it, odo=None, kpd=None, ref=REF)
    assert st.due_date == date(2027, 3, 1) and st.from_fixed and st.status == "ok"
    ev = ServiceEvent(date=date(2027, 2, 10), odometer=None, title="HU")
    it2 = _item(interval_km=None, interval_months=24, due_date=date(2027, 3, 1), links=[ev])
    st2 = svc.item_status(it2, odo=None, kpd=None, ref=REF)
    assert st2.due_date == date(2029, 2, 10) and not st2.from_fixed


def test_unknown_and_nointerval():
    assert svc.item_status(_item(), odo=1000, kpd=None, ref=REF).status == "unknown"
    assert svc.item_status(_item(interval_km=None, interval_months=None), odo=1000, kpd=None, ref=REF).status == "nointerval"


def test_consumption_full_to_full_and_missed():
    e = [
        FuelEntry(id=1, date=date(2026, 1, 1), odometer=1000, liters=50, total_cost=90, full=True, missed=False),
        FuelEntry(id=2, date=date(2026, 1, 10), odometer=1400, liters=20, total_cost=36, full=False, missed=False),
        FuelEntry(id=3, date=date(2026, 1, 20), odometer=1800, liters=28, total_cost=50, full=True, missed=False),
        FuelEntry(id=4, date=date(2026, 2, 1), odometer=2600, liters=50, total_cost=90, full=True, missed=True),
        FuelEntry(id=5, date=date(2026, 2, 10), odometer=3400, liters=52, total_cost=94, full=True, missed=False),
    ]
    segs = svc.consumption_segments(e)
    assert [s["entry_id"] for s in segs] == [3, 5]  # Abschnitt mit vergessener Tankung fehlt
    assert segs[0]["distance"] == 800 and segs[0]["l_per_100"] == 6.0
    assert segs[1]["l_per_100"] == 6.5


def test_plakette_colors():
    assert svc.plakette_color(2025) == "orange"
    assert svc.plakette_color(2026) == "blau"
    assert svc.plakette_color(2027) == "gelb"
    assert svc.plakette_color(2030) == "gruen"
    assert svc.plakette_color(2031) == "orange"


def test_tire_status():
    ts = TireSet(name="Winter", season="winter", dot="2318")
    ts.mounts.append(TireMount(from_date=date(2026, 10, 20), from_km=200000))
    ts.treads.append(TireTread(date=date(2026, 10, 20), mm=3.6))
    st = svc.tire_status(ts, 203000, ref=REF)
    assert st["mounted"] and st["km"] == 3000 and st["status"] == "soon"
    assert any("4 mm" in n for n in st["notes"]) and any("Jahre" in n for n in st["notes"])


def test_default_plan_depends_on_vehicle():
    keys = lambda *a: {r["key"] for r in catalog.default_plan(*a)}  # noqa: E731
    diesel_auto = keys("diesel", "automatik", "van")
    assert {"fuel_filter", "gearbox_oil", "timing_belt"} <= diesel_auto and "spark_plugs" not in diesel_auto
    ev = keys("elektro", "automatik", "kombi")
    assert "oil" not in ev and "gearbox_oil" not in ev and "hu" in ev
    assert {"gas", "seal", "aux_battery"} <= keys("diesel", "manuell", "camper")


def test_describe_dtc():
    d = catalog.describe_dtc("p0401")
    assert d["standard"] and d["generic"] and d["area"].startswith("Antrieb") and "Abgasrückführung" in d["description"]
    assert catalog.describe_dtc("P1234")["generic"] is False
    assert catalog.describe_dtc("01314")["standard"] is False


def test_normalize_aliases():
    d = obd.normalize({"SPEED": 50, "ENGINE_RPM": "1800", "Battery Voltage": {"value": 12.1}, "MyThing": 3, "txt": "x"})
    assert d == {"speed_kmh": 50.0, "rpm": 1800.0, "battery_v": 12.1, "x_mything": 3.0}
    assert obd.battery_state({"battery_v": 12.1}) == "soon"
    assert obd.battery_state({"battery_v": 11.5}) == "due"
    assert obd.battery_state({"battery_v": 11.5, "rpm": 800}) is None


def test_old_backfilled_event_keeps_fixed_date():
    ev = ServiceEvent(date=date(2023, 3, 5), odometer=None, title="HU alt")
    it = _item(interval_km=None, interval_months=24, due_date=date(2027, 3, 1), links=[ev])
    st = svc.item_status(it, odo=None, kpd=None, ref=REF)
    assert st.due_date == date(2027, 3, 1) and st.from_fixed


def test_long_interval_not_soon_when_forecast_far():
    it = _item(interval_km=210000, interval_months=None, base_date=date(2019, 4, 1), base_km=0)
    st = svc.item_status(it, odo=195000, kpd=38, ref=REF)  # 15.000 km bei 38 km/Tag: gut ein Jahr
    assert st.status == "ok"
    assert svc.item_status(it, odo=208000, kpd=None, ref=REF).status == "soon"  # ohne Prognose: 3.000-km-Puffer
