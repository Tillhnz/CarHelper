"""Modelldatenbank: Wartungsintervalle nach Modell, Motor, Getriebe und Serviceart.

Die Werte stammen aus Herstellerangaben und Werkstattdaten (Stand Dezember 2026) und sind Vorschläge.
Wo sich die Quellen widersprechen oder nichts Belastbares vorliegt, steht kein Wert, sondern ein Hinweis:
Ein zu langes Zahnriemen-Intervall kann den Motor kosten, also lieber eine Lücke als eine erfundene Zahl.

Aufbau
- ENGINES: Motorfamilien mit Steuertrieb (Riemen, Kette, Zahnräder) und Riemen-Intervall
- GEARBOXES: Getriebe mit Ölwechsel-Intervall
- REGIMES: Serviceart (feste Intervalle, LongLife …) mit Ölwechsel und Inspektion
- MODELS: Baureihen, die auf Motoren, Getriebe und Servicearten verweisen
"""
from __future__ import annotations

from . import catalog

# ---------- Motoren ----------
# timing: belt | chain | gear | unknown. codes: Motorkennbuchstaben bzw. deren Anfang (VW: 3 Zeichen reichen).

_E = dict  # nur zur Lesbarkeit

ENGINES: dict[str, dict] = {
    # VW T4
    "vw-t4-19d": _E(name="1.9 D / 1.9 TD", fuel="diesel", timing="belt", belt_km=120000, codes=["1X", "ABL"]),
    "vw-t4-24d": _E(name="2.4 D", fuel="diesel", timing="belt", belt_km=120000, codes=["AAB", "AJA"]),
    "vw-t4-25tdi": _E(name="2.5 TDI (Fünfzylinder)", fuel="diesel", timing="belt", belt_km=120000,
                      codes=["ACV", "AHY", "AJT", "AUF", "AXG", "AXL", "AYC", "AYY"],
                      note="Den Riemen der Einspritzpumpe gleich mit erneuern. VW empfiehlt, den Zahnriemen bei "
                           "jeder Inspektion (alle 30.000 km) prüfen zu lassen."),
    "vw-t4-25": _E(name="2.5 Benziner", fuel="benzin", timing="belt", belt_km=120000, codes=["AAF", "ACU", "AET", "APL", "AVT"]),
    "vw-t4-20": _E(name="2.0 Benziner", fuel="benzin", timing="belt", codes=["AAC"],
                   note="Kein festes Intervall bekannt. Im Serviceheft nachsehen und regelmäßig prüfen lassen."),
    "vw-t4-vr6": _E(name="2.8 VR6", fuel="benzin", timing="chain", codes=["AES", "AMV"]),
    # VW T5
    "vw-t5-19tdi": _E(name="1.9 TDI", fuel="diesel", timing="belt", belt_km=120000, codes=["AXB", "AXC", "BRR", "BRS"],
                      note="Je nach Baujahr nennt VW auch 90.000 km. Bitte im Serviceheft nachsehen."),
    "vw-t5-25tdi": _E(name="2.5 TDI (Fünfzylinder, Pumpe-Düse)", fuel="diesel", timing="gear",
                      codes=["AXD", "AXE", "BNZ", "BPC", "BLJ", "BLK", "BAC"],
                      note="Nockenwellen über Zahnräder, kein Zahnriemen. Bekannte Schwachstellen sind eingelaufene "
                           "Nockenwellen und der Abgaskrümmer: auf richtiges Öl achten."),
    "vw-t5-20tdi": _E(name="2.0 TDI / BiTDI (Common Rail)", fuel="diesel", timing="belt", belt_km=210000,
                      codes=["CAA", "CCH", "CFC", "CXG", "CXH"]),
    "vw-t5-20": _E(name="2.0 Benziner", fuel="benzin", timing="belt", codes=["AXA"],
                   note="Intervall laut Serviceheft."),
    "vw-t5-20tsi": _E(name="2.0 TSI", fuel="benzin", timing="chain", codes=["CJK"]),
    "vw-t5-32": _E(name="3.2 V6", fuel="benzin", timing="chain", codes=["BKK"]),
    # VW T6 / T6.1
    "vw-t6-20tdi": _E(name="2.0 TDI / BiTDI", fuel="diesel", timing="belt", belt_km=210000,
                      codes=["CAA", "CFC", "CXE", "CXF", "CXG", "CXH", "DNA"]),
    "vw-t61-20tdi": _E(name="2.0 TDI / BiTDI", fuel="diesel", timing="belt", belt_km=210000,
                       codes=["CXE", "CXF", "CXH", "DNA", "DMZ"],
                       note="Für den T6.1 verweist VW auf das Serviceheft. Beim T6 mit denselben Motoren sind es "
                            "210.000 km. Bitte im Serviceheft gegenprüfen."),
    "vw-t6-20tsi": _E(name="2.0 TSI", fuel="benzin", timing="chain", codes=["CJK"]),
    # VW Sharan 7M (auch Seat Alhambra 7M, Ford Galaxy 1)
    "vw-7m-19tdi": _E(name="1.9 TDI", fuel="diesel", timing="belt", belt_km=90000,
                      codes=["1Z", "AHU", "AFN", "AVG", "ANU", "AUY", "ASZ", "BTB", "BVK"],
                      note="Bei einem Sharan 1.9 TDI von 2007 sind es 90.000 km, ältere Baujahre teils weniger. "
                           "Bitte im Serviceheft nachsehen."),
    "vw-7m-20tdi": _E(name="2.0 TDI (Pumpe-Düse)", fuel="diesel", timing="belt", codes=["BRT", "BVH"],
                      note="Beim gleichen Motor in anderen VW 120.000 bis 150.000 km. Intervall im Serviceheft nachsehen."),
    "vw-7m-18t": _E(name="1.8 T", fuel="benzin", timing="belt", codes=["AJH", "AWC"], note="Intervall laut Serviceheft."),
    "vw-7m-20": _E(name="2.0 Benziner", fuel="benzin", timing="belt", codes=["ADY", "ATM"],
                   note="VW gibt kein festes Intervall vor. Regelmäßig prüfen lassen."),
    "vw-7m-vr6": _E(name="2.8 VR6", fuel="benzin", timing="chain", codes=["AAA", "AMY", "AYL", "BRB"]),
    # VW Sharan 7N (auch Seat Alhambra 710/711)
    "vw-7n-20tdi": _E(name="2.0 TDI (bis 2015)", fuel="diesel", timing="belt", belt_km=210000,
                      codes=["CFF", "CFG"]),
    "vw-7n-20tdi-ea288": _E(name="2.0 TDI (ab 2015)", fuel="diesel", timing="belt", belt_km=210000,
                            codes=["CUV", "CUW", "DFL", "DFM", "DLT", "DLU"]),
    "vw-7n-14tsi-chain": _E(name="1.4 TSI (bis 2015)", fuel="benzin", timing="chain", codes=["CAV", "CTH"]),
    "vw-7n-14tsi-belt": _E(name="1.4 TSI (ab 2015)", fuel="benzin", timing="belt", codes=["CZD", "DJK"],
                           note="Seit dem Facelift Ende 2015 mit Zahnriemen. VW sieht meist eine Prüfung statt eines "
                                "festen Wechsels vor, siehe Serviceheft."),
    "vw-7n-20tsi": _E(name="2.0 TSI", fuel="benzin", timing="chain", codes=["CCZ", "DED"]),
    # VW-Konzern allgemein (Golf, Passat, Touran, Tiguan, Caddy, Octavia …)
    "vag-19tdi": _E(name="1.9 TDI", fuel="diesel", timing="belt", codes=["1Z", "AGR", "ALH", "AJM", "ASZ", "ATD", "AVB", "AXR", "BJB", "BKC", "BLS", "BXE", "BRU", "BSU", "BXF"],
                    note="Je nach Modell und Baujahr 60.000 bis 150.000 km. Unbedingt im Serviceheft nachsehen und eintragen."),
    "vag-20tdi-pd": _E(name="2.0 TDI Pumpe-Düse (bis ca. 2008)", fuel="diesel", timing="belt",
                       codes=["AZV", "BKD", "BKP", "BMM", "BMP", "BMN", "BMR", "BRE", "BVE"],
                       note="Je nach Baujahr 120.000 oder 150.000 km. Bitte im Serviceheft nachsehen."),
    "vag-ea189": _E(name="1.6 / 2.0 TDI Common Rail (ca. 2008–2015)", fuel="diesel", timing="belt", belt_km=210000,
                    codes=["CAY", "CAG", "CAH", "CBA", "CBB", "CBD", "CEG", "CFF", "CFG", "CFH", "CJA", "CLC", "CLJ", "CUN"],
                    note="Bei frühen Baujahren (bis 2009) teils 180.000 km."),
    "vag-ea288": _E(name="1.6 / 2.0 TDI (ab ca. 2013)", fuel="diesel", timing="belt", belt_km=210000,
                    codes=["CLH", "CRB", "CRF", "CRK", "CRL", "CRM", "CUP", "CUU", "CXX", "DBG", "DCX", "DCY", "DDA", "DFB",
                           "DFC", "DFE", "DFF", "DFG", "DFH", "DGC", "DTR", "DTT"],
                    note="In Ländern mit viel Staub verkürzt VW auf 120.000 km."),
    "vag-14tsi-chain": _E(name="1.2 / 1.4 TSI mit Kette (bis ca. 2013)", fuel="benzin", timing="chain",
                          codes=["BMY", "BLG", "BWK", "CAV", "CAX", "CBZ", "CDG", "CTH", "CTK"]),
    "vag-ea211": _E(name="1.0 / 1.2 / 1.4 TSI mit Zahnriemen (ab ca. 2012)", fuel="benzin", timing="belt",
                    codes=["CHZ", "CJZ", "CMB", "CPT", "CPV", "CPW", "CXS", "CZC", "CZD", "CZE", "DJK"],
                    note="Meist ein Prüfintervall statt eines festen Wechsels. Siehe Serviceheft."),
    "vag-15tsi": _E(name="1.5 TSI (EA211 evo)", fuel="benzin", timing="belt", belt_km=240000,
                    codes=["DAC", "DAD", "DHF", "DPB", "DPC", "DXD", "DXDB"]),
    "vag-ea888": _E(name="1.8 / 2.0 TSI (EA888)", fuel="benzin", timing="chain",
                    codes=["BYT", "BZB", "CAB", "CCZ", "CDA", "CDAA", "CHH", "CJE", "CJS", "CJX", "CZP", "DKF", "DKZ", "DNF"]),
    # Ford Transit/Tourneo Custom, Nugget
    "ford-22tdci": _E(name="2.2 TDCi (Duratorq)", fuel="diesel", timing="chain", codes=["CVF", "CYF", "DRF"]),
    "ford-20ecoblue": _E(name="2.0 EcoBlue / TDCi (2016–2023)", fuel="diesel", timing="belt", belt_km=160000, belt_months=72,
                         codes=["YLF", "YMF", "YNF", "BJF", "BKF", "BLF", "BCF"],
                         note="Der Zahnriemen läuft im Motoröl. Ford hat das Intervall Anfang 2024 von 10 Jahren oder "
                              "240.000 km auf 6 Jahre oder 160.000 km verkürzt, weil Diesel aus der Partikelfilter-"
                              "Regeneration das Öl verdünnt und den Riemen angreift. Spanner, Umlenkrollen und "
                              "Ölpumpenriemen mitwechseln, nur Öl mit Ford-Freigabe verwenden."),
    "ford-20ecoblue-g2": _E(name="2.0 EcoBlue (ab 2023)", fuel="diesel", timing="belt",
                            codes=["BCFA", "BFJA", "BJAA", "BJFA", "BKAA", "BKFA", "BKFB"],
                            note="Zahnriemen im Ölbad. Das Intervall steht im Serviceheft."),
    # Mercedes
    "mb-om646": _E(name="2.2 CDI (OM646)", fuel="diesel", timing="chain", codes=["OM646", "646"]),
    "mb-om651": _E(name="2.1 CDI / BlueTEC (OM651)", fuel="diesel", timing="chain", codes=["OM651", "651"],
                   note="Die Steuerkette kann sich bei hoher Laufleistung längen. Bei Rasseln beim Kaltstart prüfen lassen."),
    "mb-om654": _E(name="2.0 CDI (OM654)", fuel="diesel", timing="chain", codes=["OM654", "654"]),
    "mb-om642": _E(name="3.0 V6 CDI (OM642)", fuel="diesel", timing="chain", codes=["OM642", "642"]),
    "mb-r9m": _E(name="1.6 CDI (Renault-Motor, Frontantrieb)", fuel="diesel", timing="chain", codes=["OM622", "R9M"]),
    # Fiat Ducato, Citroën Jumper, Peugeot Boxer
    "fiat-23mj": _E(name="2.3 Multijet", fuel="diesel", timing="belt", belt_km=120000, belt_months=60,
                    codes=["F1AE", "F1AGL"],
                    note="Je nach Baujahr und Abgasnorm nennt Fiat auch bis 180.000 km. Die 5 Jahre gelten fast "
                         "immer, und bei Wohnmobilen mit wenig Kilometern ist die Zeit meist zuerst erreicht."),
    "fiat-22mj-2021": _E(name="2.2 Multijet (ab 2021)", fuel="diesel", timing="belt", belt_km=180000, belt_months=120,
                         codes=[]),
    "fiat-30mj": _E(name="3.0 Multijet", fuel="diesel", timing="unknown", codes=["F1CE", "F1C"],
                    note="Steuertrieb und Intervall bitte im Serviceheft nachsehen."),
    "psa-22hdi": _E(name="2.2 HDi / 2.2 Multijet (2006–2016)", fuel="diesel", timing="chain",
                    codes=["4HV", "4HU", "4HG", "4HH", "4HJ", "P22DTE"]),
    "psa-20bluehdi": _E(name="2.0 BlueHDi (2015–2019)", fuel="diesel", timing="belt", codes=["AHM", "AHN", "AHP", "DW10FU"],
                        note="Intervall laut Serviceheft."),
    "psa-22bluehdi": _E(name="2.2 BlueHDi (ab 2019)", fuel="diesel", timing="belt", codes=["4HA", "4HB", "4HC", "B22", "DW12RU"],
                        note="Intervall laut Serviceheft."),
    # Renault Trafic, Opel Vivaro, Nissan Primastar/NV300, Fiat Talento
    "ren-19dci": _E(name="1.9 dCi", fuel="diesel", timing="belt", codes=["F9Q"], note="Intervall laut Serviceheft."),
    "ren-20dci": _E(name="2.0 dCi / CDTI", fuel="diesel", timing="chain", codes=["M9R"]),
    "ren-25dci": _E(name="2.5 dCi", fuel="diesel", timing="unknown", codes=["G9U"],
                    note="Steuertrieb und Intervall bitte im Serviceheft nachsehen."),
    "ren-16dci": _E(name="1.6 dCi / CDTI", fuel="diesel", timing="chain", codes=["R9M"]),
}

# ---------- Getriebe ----------

GEARBOXES: dict[str, dict] = {
    "manual": _E(name="Schaltgetriebe", transmission="manuell"),
    "dq250": _E(name="DSG 6-Gang, nass (DQ250)", transmission="automatik", oil_km=60000,
                hint="Öl und Filter alle 60.000 km. Danach die Kupplungen anlernen lassen."),
    "dq500": _E(name="DSG 7-Gang, nass (DQ500)", transmission="automatik", oil_km=60000,
                hint="Öl alle 60.000 km, bei Anhängerbetrieb oder schwerem Einsatz eher früher."),
    "dq381": _E(name="DSG 7-Gang, nass (DQ381, ab 2018)", transmission="automatik", oil_km=120000,
                hint="VW nennt 120.000 km. Einige Werkstätten raten bei Anhänger oder sportlicher Fahrweise zu 60.000 km."),
    "dq200": _E(name="DSG 7-Gang, trocken (DQ200)", transmission="automatik",
                hint="Trockene Kupplungen, laut Hersteller kein Ölwechsel vorgesehen."),
    "auto": _E(name="Wandlerautomatik", transmission="automatik",
               hint="Ob und wann das Öl gewechselt wird, steht im Serviceheft."),
}

# ---------- Servicearten ----------
# oil/inspection: (km, Monate). years: Baujahre, für die die Serviceart Standard ist.

REGIMES: dict[str, dict] = {
    "vw-fixed": _E(name="Feste Intervalle", oil=(15000, 12), inspection=(30000, 24),
                   hint="Die erste Inspektion ist oft nach 3 Jahren fällig, danach alle 2 Jahre."),
    "vw-ll": _E(name="LongLife (flexibel, Anzeige im Tacho)", oil=(30000, 24), inspection=(30000, 24),
                hint="Bei LongLife zeigt das Auto den Termin an, je nach Fahrweise früher. Die Werte hier sind das Maximum."),
    "vw-t4-fixed": _E(name="Feste Intervalle", oil=(15000, 12), inspection=(30000, 24)),
    "vw-t4-ll": _E(name="LongLife (ab ca. 2000)", oil=(30000, 24), inspection=(30000, 24),
                   hint="LongLife gibt es erst bei Fahrzeugen ab etwa 2000 mit der PR-Nummer QG1 im Fahrzeugdatenträger."),
    "vw-t5-fixed": _E(name="Feste Intervalle", oil=(15000, 12), inspection=(30000, 24),
                      hint="Seit 2005 trennt VW Ölwechsel-Service und Inspektion. Die erste Inspektion ist nach 3 Jahren fällig."),
    "vw-t5-ll": _E(name="LongLife (flexibel)", oil=(30000, 24), inspection=(30000, 24),
                   by_engine={"vw-t5-20tdi": {"oil": (40000, 24)}},
                   hint="Der 2.0 TDI darf mit LongLife bis 40.000 km fahren, die anderen Motoren bis 30.000 km."),
    "vw-t6-fixed": _E(name="Feste Intervalle", oil=(15000, 12), inspection=(30000, 24),
                      hint="Beim Bus und Multivan nennt VW teils 20.000 km für den Ölwechsel."),
    "vw-t6-ll": _E(name="LongLife (flexibel)", oil=(30000, 24), inspection=(30000, 24)),
    "ford-22": _E(name="Ford-Plan 2.2 TDCi", oil=(25000, 12), inspection=(25000, 12)),
    "ford-eco-15": _E(name="Gebaut bis 08/2018", oil=(60000, 24), inspection=(60000, 24), years=(2015, 2018),
                      items={"cabin_filter": (60000, 24)}),
    "ford-eco-18": _E(name="Gebaut 08/2018 bis 06/2021", oil=(40000, 24), inspection=(40000, 12),
                      years=(2018, 2021), items={"cabin_filter": (60000, 24)},
                      hint="Bei diesen Baujahren kommt eine jährliche Inspektion dazu."),
    "ford-eco-21": _E(name="Gebaut ab 07/2021", oil=(40000, 24), inspection=(40000, 24), years=(2021, 2030),
                      items={"cabin_filter": (60000, 24)}),
    "mb-447": _E(name="ASSYST (Anzeige im Tacho)", oil=(40000, 24), inspection=(40000, 24),
                 hint="ASSYST berechnet den Termin nach Fahrweise. Die Werte hier sind das Maximum."),
    "mb-639": _E(name="ASSYST, verlängertes Intervall", oil=(30000, 24), inspection=(30000, 24),
                 hint="Ohne verlängertes Intervall jährlich. ASSYST zeigt den Termin an."),
}

# ---------- Modelle ----------

_VAG_PLAN = ["vw-fixed", "vw-ll"]
_VAG_ENGINES = ["vag-19tdi", "vag-20tdi-pd", "vag-ea189", "vag-ea288", "vag-14tsi-chain", "vag-ea211", "vag-15tsi", "vag-ea888"]
_VAG_GEAR = ["manual", "dq200", "dq250", "dq381", "auto"]
_DUC_ENGINES = ["fiat-23mj", "fiat-22mj-2021", "fiat-30mj", "psa-22hdi", "psa-20bluehdi", "psa-22bluehdi"]
_TRAFIC_2 = ["ren-19dci", "ren-20dci", "ren-25dci"]
_TRAFIC_3 = ["ren-16dci", "ren-20dci"]
_WOHN = "camper"

_M = dict

MODELS: list[dict] = [
    # VW Bus
    _M(id="vw-t4", make="VW", name="Transporter T4", years=(1990, 2003), body="transporter",
       aliases=["T4", "Multivan T4", "Caravelle T4", "Transporter IV", "Bulli T4"],
       engines=["vw-t4-19d", "vw-t4-24d", "vw-t4-25tdi", "vw-t4-25", "vw-t4-20", "vw-t4-vr6"],
       gearboxes=["manual", "auto"], regimes=["vw-t4-fixed", "vw-t4-ll"]),
    _M(id="vw-t4-california", make="VW", name="California T4", years=(1991, 2003), body=_WOHN,
       aliases=["California T4", "Westfalia T4"], base="vw-t4"),
    _M(id="vw-t5", make="VW", name="Transporter T5 / T5.1", years=(2003, 2015), body="transporter",
       aliases=["T5", "T5.1", "Multivan T5", "Caravelle T5", "Transporter V", "Bulli T5"],
       engines=["vw-t5-19tdi", "vw-t5-25tdi", "vw-t5-20tdi", "vw-t5-20", "vw-t5-20tsi", "vw-t5-32"],
       gearboxes=["manual", "auto", "dq500"], regimes=["vw-t5-fixed", "vw-t5-ll"], awd="4MOTION"),
    _M(id="vw-t5-california", make="VW", name="California T5", years=(2004, 2015), body=_WOHN,
       aliases=["California T5", "California Beach T5", "California Comfortline"], base="vw-t5"),
    _M(id="vw-t6", make="VW", name="Transporter T6", years=(2015, 2019), body="transporter",
       aliases=["T6", "Multivan T6", "Caravelle T6", "Transporter VI", "Bulli T6"],
       engines=["vw-t6-20tdi", "vw-t6-20tsi"], gearboxes=["manual", "dq500"], regimes=["vw-t6-fixed", "vw-t6-ll"],
       awd="4MOTION"),
    _M(id="vw-t6-california", make="VW", name="California T6", years=(2015, 2019), body=_WOHN,
       aliases=["California T6", "California Ocean T6", "California Beach T6", "California Coast T6"], base="vw-t6"),
    _M(id="vw-t61", make="VW", name="Transporter T6.1", years=(2019, 2024), body="transporter",
       aliases=["T6.1", "Multivan 6.1", "Caravelle 6.1", "Bulli T6.1"],
       engines=["vw-t61-20tdi"], gearboxes=["manual", "dq500"], regimes=["vw-t6-fixed", "vw-t6-ll"], awd="4MOTION"),
    _M(id="vw-t61-california", make="VW", name="California 6.1", years=(2019, 2024), body=_WOHN,
       aliases=["California 6.1", "California T6.1", "Grand California"], base="vw-t61"),
    # VW Sharan / Seat Alhambra
    _M(id="vw-sharan-7m", make="VW", name="Sharan 7M", years=(1995, 2010), body="van",
       aliases=["Sharan", "Sharan 1", "Alhambra 7M", "Seat Alhambra", "Galaxy"],
       engines=["vw-7m-19tdi", "vw-7m-20tdi", "vw-7m-18t", "vw-7m-20", "vw-7m-vr6"],
       gearboxes=["manual", "auto"], regimes=["vw-fixed", "vw-ll"], awd="4MOTION / syncro"),
    _M(id="vw-sharan-7n", make="VW", name="Sharan 7N", years=(2010, 2022), body="van",
       aliases=["Sharan", "Sharan 2", "Alhambra 710", "Alhambra 711", "Seat Alhambra"],
       engines=["vw-7n-20tdi", "vw-7n-20tdi-ea288", "vw-7n-14tsi-chain", "vw-7n-14tsi-belt", "vw-7n-20tsi"],
       gearboxes=["manual", "dq250"], regimes=["vw-fixed", "vw-ll"], awd="4MOTION"),
    # VW-Konzern allgemein
    _M(id="vw-golf", make="VW", name="Golf V bis VIII", years=(2003, 2026), body="kombi",
       aliases=["Golf", "Golf 5", "Golf 6", "Golf 7", "Golf 8", "Golf Variant", "Golf Plus", "Golf Sportsvan"],
       engines=_VAG_ENGINES, gearboxes=_VAG_GEAR, regimes=_VAG_PLAN, awd="4MOTION"),
    _M(id="vw-passat", make="VW", name="Passat B6 bis B8", years=(2005, 2023), body="kombi",
       aliases=["Passat", "Passat Variant", "Passat B6", "Passat B7", "Passat B8", "CC"],
       engines=_VAG_ENGINES, gearboxes=_VAG_GEAR + ["dq500"], regimes=_VAG_PLAN, awd="4MOTION"),
    _M(id="vw-touran", make="VW", name="Touran", years=(2003, 2026), body="van",
       aliases=["Touran", "Touran 1T", "Touran 5T"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR, regimes=_VAG_PLAN),
    _M(id="vw-tiguan", make="VW", name="Tiguan", years=(2007, 2026), body="suv",
       aliases=["Tiguan", "Tiguan Allspace"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR + ["dq500"], regimes=_VAG_PLAN,
       awd="4MOTION"),
    _M(id="vw-caddy", make="VW", name="Caddy", years=(2004, 2026), body="van",
       aliases=["Caddy", "Caddy Maxi", "Caddy California"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR, regimes=_VAG_PLAN,
       awd="4MOTION"),
    _M(id="skoda-octavia", make="Skoda", name="Octavia II bis IV", years=(2004, 2026), body="kombi",
       aliases=["Octavia", "Octavia Combi"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR, regimes=_VAG_PLAN, awd="4x4"),
    _M(id="skoda-superb", make="Skoda", name="Superb II bis IV", years=(2008, 2026), body="kombi",
       aliases=["Superb", "Superb Combi"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR + ["dq500"], regimes=_VAG_PLAN,
       awd="4x4"),
    _M(id="seat-leon", make="Seat", name="Leon", years=(2005, 2026), body="kombi",
       aliases=["Leon", "Leon ST", "Cupra Leon"], engines=_VAG_ENGINES, gearboxes=_VAG_GEAR, regimes=_VAG_PLAN),
    # Ford
    _M(id="ford-custom-1", make="Ford", name="Transit Custom / Tourneo Custom", years=(2012, 2023),
       body="transporter", aliases=["Transit Custom", "Tourneo Custom", "V362"],
       engines=["ford-22tdci", "ford-20ecoblue"], gearboxes=["manual", "auto"],
       regimes=["ford-22", "ford-eco-15", "ford-eco-18", "ford-eco-21"]),
    _M(id="ford-nugget-1", make="Ford", name="Nugget / Nugget Plus", years=(2013, 2023), body=_WOHN,
       aliases=["Nugget", "Ford Nugget", "Nugget Plus", "Westfalia Nugget", "Transit Custom Nugget"],
       base="ford-custom-1",
       extra_hint="Westfalia verlangt für die Dichtigkeitsgarantie des Aufstelldachs meist eine jährliche Prüfung."),
    _M(id="ford-custom-2", make="Ford", name="Transit Custom / Tourneo Custom (neu)", years=(2023, 2026),
       body="transporter", aliases=["Transit Custom 2024", "Tourneo Custom 2024", "V710"],
       engines=["ford-20ecoblue-g2"], gearboxes=["manual", "auto"], regimes=["ford-eco-21"]),
    _M(id="ford-nugget-2", make="Ford", name="Nugget (neu)", years=(2024, 2026), body=_WOHN,
       aliases=["Nugget 2024", "neuer Nugget"], base="ford-custom-2"),
    # Mercedes
    _M(id="mb-447", make="Mercedes-Benz", name="Vito / V-Klasse W447", years=(2014, 2024), body="van",
       aliases=["Vito", "V-Klasse", "W447", "V 220", "V 250"],
       engines=["mb-r9m", "mb-om651", "mb-om654"], gearboxes=["manual", "auto"], regimes=["mb-447"], awd="4MATIC"),
    _M(id="mb-447-marco-polo", make="Mercedes-Benz", name="Marco Polo (W447)", years=(2014, 2024), body=_WOHN,
       aliases=["Marco Polo", "Marco Polo Horizon", "Westfalia Marco Polo"], base="mb-447"),
    _M(id="mb-639", make="Mercedes-Benz", name="Vito / Viano W639", years=(2003, 2014), body="van",
       aliases=["Viano", "Vito W639", "W639"], engines=["mb-om646", "mb-om651", "mb-om642"],
       gearboxes=["manual", "auto"], regimes=["mb-639"], awd="4MATIC"),
    _M(id="mb-sprinter-906", make="Mercedes-Benz", name="Sprinter 906", years=(2006, 2018), body="transporter",
       aliases=["Sprinter", "Sprinter 906", "NCV3"], engines=["mb-om646", "mb-om651", "mb-om642"],
       gearboxes=["manual", "auto"], regimes=[]),
    _M(id="mb-sprinter-907", make="Mercedes-Benz", name="Sprinter 907/910", years=(2018, 2026), body="transporter",
       aliases=["Sprinter 907", "Sprinter 910", "Sprinter 2018"], engines=["mb-om651", "mb-om654", "mb-om642"],
       gearboxes=["manual", "auto"], regimes=[]),
    # Fiat Ducato und Geschwister (häufigste Wohnmobil-Basis)
    _M(id="fiat-ducato-250", make="Fiat", name="Ducato III", years=(2006, 2026), body="transporter",
       aliases=["Ducato", "Ducato 250", "Ducato 8", "Ducato X250", "X290"], engines=_DUC_ENGINES,
       gearboxes=["manual", "auto"], regimes=[]),
    _M(id="fiat-ducato-camper", make="Fiat", name="Wohnmobil auf Ducato-Basis", years=(2006, 2026), body=_WOHN,
       aliases=["Wohnmobil Ducato", "Kastenwagen Ducato", "Pössl", "Hymer", "Knaus", "Weinsberg", "Carado", "Sunlight", "Dethleffs",
                "Bürstner", "Clever", "Westfalia Ducato"],
       base="fiat-ducato-250"),
    _M(id="citroen-jumper", make="Citroën", name="Jumper / Boxer", years=(2006, 2026), body="transporter",
       aliases=["Jumper", "Peugeot Boxer", "Boxer"], engines=["psa-22hdi", "psa-20bluehdi", "psa-22bluehdi"],
       gearboxes=["manual", "auto"], regimes=[]),
    # Renault Trafic und Geschwister
    _M(id="renault-trafic-2", make="Renault", name="Trafic II / Vivaro A", years=(2001, 2014), body="transporter",
       aliases=["Trafic", "Opel Vivaro A", "Vivaro", "Nissan Primastar"], engines=_TRAFIC_2,
       gearboxes=["manual", "auto"], regimes=[]),
    _M(id="renault-trafic-3", make="Renault", name="Trafic III / Vivaro B", years=(2014, 2026), body="transporter",
       aliases=["Trafic", "Opel Vivaro B", "Vivaro", "Nissan NV300", "Fiat Talento"], engines=_TRAFIC_3,
       gearboxes=["manual", "auto"], regimes=[]),
]

_BY_ID = {m["id"]: m for m in MODELS}

DISCLAIMER = ("Vorschläge aus Herstellerangaben und Werkstattdaten. Maßgeblich ist das Serviceheft deines Fahrzeugs: "
              "Intervalle ändern sich mit Baujahr, Ausstattung und Einsatz.")


def _resolved(m: dict) -> dict:
    """Ableitungen (z. B. California) erben Motoren, Getriebe und Servicearten von der Basis."""
    if "base" not in m:
        return m
    base = _BY_ID[m["base"]]
    return {**base, **{k: v for k, v in m.items() if k != "base"}}


def get_model(model_id: str) -> dict | None:
    m = _BY_ID.get(model_id)
    return _resolved(m) if m else None


def list_models() -> list[dict]:
    return [{"id": m["id"], "make": m["make"], "name": m["name"], "years": list(m["years"]), "body": m["body"],
             "aliases": m.get("aliases", [])} for m in MODELS]


def model_detail(model_id: str) -> dict | None:
    m = get_model(model_id)
    if not m:
        return None
    return {
        "id": m["id"], "make": m["make"], "name": m["name"], "years": list(m["years"]), "body": m["body"],
        "engines": [{"id": e, **_public_engine(ENGINES[e])} for e in m["engines"]],
        "gearboxes": [{"id": g, **GEARBOXES[g]} for g in m["gearboxes"]],
        "regimes": [{"id": r, "name": REGIMES[r]["name"], "years": list(REGIMES[r].get("years") or [])} for r in m["regimes"]],
        "awd": m.get("awd"), "disclaimer": DISCLAIMER,
    }


def _public_engine(e: dict) -> dict:
    return {"name": e["name"], "fuel": e["fuel"], "timing": e["timing"], "belt_km": e.get("belt_km"),
            "belt_months": e.get("belt_months"), "codes": e.get("codes", []), "note": e.get("note")}


# ---------- Erkennen ----------

def _norm(s: str | None) -> str:
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def engine_for_code(model: dict, code: str | None) -> str | None:
    c = (code or "").strip().upper().replace(" ", "")
    if not c:
        return None
    best, best_len = None, 0
    for eid in model["engines"]:
        for root in ENGINES[eid].get("codes", []):
            r = root.upper()
            if c.startswith(r) and len(r) > best_len:
                best, best_len = eid, len(r)
    return best


def guess(make: str | None, model: str | None, variant: str | None = None, year: int | None = None,
          engine_code: str | None = None, fuel: str | None = None, transmission: str | None = None,
          body: str | None = None) -> dict | None:
    """Bestes passendes Modell samt Motor zu den Fahrzeugdaten, oder None."""
    text = _norm(f"{make} {model} {variant}")
    if not text:
        return None
    import re
    tokens = {t for t in (_norm(w) for w in re.split(r"[\s/,()\-]+", f"{make} {model} {variant}")) if t}

    def matches(alias: str) -> bool:
        a = _norm(alias)
        if not a:
            return False
        parts = [_norm(w) for w in re.split(r"[\s/,()\-]+", alias) if _norm(w)]
        return a in text or (len(parts) > 1 and all(p in tokens for p in parts))

    scored = []
    for m in MODELS:
        names = [m["name"], *m.get("aliases", [])]
        hit = max((len(_norm(n)) for n in names if matches(n)), default=0)
        if not hit:
            continue
        score = hit
        mk = _norm(m["make"])
        if mk and mk in _norm(make or "") + _norm(model or ""):
            score += 5
        lo, hi = m["years"]
        if year:
            score += 6 if lo <= year <= hi else -8
        if body == _WOHN and m["body"] == _WOHN:
            score += 4
        elif body and body != _WOHN and m["body"] == _WOHN:
            score -= 3
        rm = _resolved(m)
        if engine_for_code(rm, engine_code):
            score += 10
        scored.append((score, m["id"]))
    if not scored:
        return None
    scored.sort(reverse=True)
    mid = scored[0][1]
    m = get_model(mid)
    eid = engine_for_code(m, engine_code)
    if not eid and fuel:
        same = [e for e in m["engines"] if ENGINES[e]["fuel"] == fuel]
        eid = same[0] if len(same) == 1 else None
    gearbox = "manual" if transmission == "manuell" else None
    if transmission == "automatik":
        autos = [g for g in m["gearboxes"] if GEARBOXES[g]["transmission"] == "automatik"]
        gearbox = autos[0] if len(autos) == 1 else None
    return {"model": mid, "engine": eid, "gearbox": gearbox, "regime": default_regime(m, year), "awd": False}


def default_regime(m: dict, year: int | None) -> str | None:
    regs = m["regimes"]
    if not regs:
        return None
    if year:
        for r in regs:
            yrs = REGIMES[r].get("years")
            if yrs and yrs[0] <= year <= yrs[1]:
                return r
    with_years = [r for r in regs if REGIMES[r].get("years")]
    return (with_years[-1] if with_years else regs[0])


# ---------- Plan berechnen ----------

def _join(*parts: str | None) -> str | None:
    t = " ".join(p.strip() for p in parts if p and p.strip())
    return t or None


def suggest_plan(profile: dict, year: int | None = None) -> dict:
    """Wartungsplan zum Profil {model, engine, gearbox, regime, awd}.

    Ergebnis: {"fuel", "transmission", "body", "items": [...], "removed": [keys], "notes": [...]}.
    removed sind Punkte, die es bei diesem Motor nicht gibt (z. B. Zahnriemen bei Steuerkette).
    """
    m = get_model(profile.get("model") or "")
    if not m:
        raise ValueError("Unbekanntes Modell")
    eid = profile.get("engine")
    if eid and eid not in m["engines"]:
        raise ValueError("Motor passt nicht zum Modell")
    gid = profile.get("gearbox") or "manual"
    if gid not in m["gearboxes"]:
        raise ValueError("Getriebe passt nicht zum Modell")
    rid = profile.get("regime") or default_regime(m, year)
    if rid and rid not in m["regimes"]:
        raise ValueError("Serviceart passt nicht zum Modell")

    engine = ENGINES.get(eid) if eid else None
    gear = GEARBOXES[gid]
    regime = REGIMES.get(rid) if rid else None
    fuel = engine["fuel"] if engine else (profile.get("fuel") or "diesel")
    transmission = gear["transmission"]
    body = m["body"]
    items = {i["key"]: dict(i, source=None) for i in catalog.default_plan(fuel, transmission, body)}
    removed: list[str] = []
    notes: list[str] = []

    if regime:
        oil = regime["oil"]
        insp = regime["inspection"]
        over = (regime.get("by_engine") or {}).get(eid or "", {})
        oil = over.get("oil", oil)
        insp = over.get("inspection", insp)
        if "oil" in items:
            items["oil"].update(interval_km=oil[0], interval_months=oil[1],
                                hint=_join(regime.get("hint")), source=regime["name"])
        items["inspection"].update(interval_km=insp[0], interval_months=insp[1],
                                   hint=_join("Umfang laut Serviceplan.", regime.get("hint") if "oil" not in items else None),
                                   source=regime["name"])
        for key, (km, months) in (regime.get("items") or {}).items():
            if key in items:
                items[key].update(interval_km=km, interval_months=months, source=regime["name"])
    else:
        notes.append("Für dieses Modell sind keine Serviceintervalle hinterlegt. Ölwechsel und Inspektion bleiben bei "
                     "allgemeinen Richtwerten, bitte mit dem Serviceheft abgleichen.")

    if "timing_belt" in items:
        if engine is None:
            pass
        elif engine["timing"] in ("chain", "gear"):
            items.pop("timing_belt")
            removed.append("timing_belt")
            notes.append(f"{engine['name']}: " + ("Steuerkette" if engine["timing"] == "chain" else "Zahnradantrieb")
                         + ", kein Zahnriemenwechsel.")
        elif engine["timing"] == "belt":
            items["timing_belt"].update(
                interval_km=engine.get("belt_km"), interval_months=engine.get("belt_months"),
                hint=_join(engine.get("note"), "Wasserpumpe, Spann- und Umlenkrollen mitwechseln."
                           if engine.get("belt_km") else None) or items["timing_belt"]["hint"],
                source=engine["name"])
        else:
            items["timing_belt"].update(
                title="Zahnriemen oder Steuerkette prüfen",
                hint=_join(engine.get("note"), "Hat der Motor einen Zahnriemen, das Intervall hier eintragen."),
                source=engine["name"])
    if engine and engine.get("note") and engine["timing"] in ("chain", "gear"):
        notes.append(engine["note"])

    if transmission == "automatik":
        if gear.get("oil_km") or gear.get("oil_months"):
            items.setdefault("gearbox_oil", {"key": "gearbox_oil", "title": "Getriebeöl Automatik", "kind": "service"})
            items["gearbox_oil"].update(title=f"Getriebeöl {gear['name'].split(',')[0]}", interval_km=gear.get("oil_km"),
                                        interval_months=gear.get("oil_months"), hint=gear.get("hint"), source=gear["name"])
        elif gid == "dq200":
            if items.pop("gearbox_oil", None):
                removed.append("gearbox_oil")
            notes.append(gear["hint"])
        elif "gearbox_oil" in items:
            items["gearbox_oil"].update(interval_km=None, interval_months=None, hint=gear.get("hint"), source=gear["name"])

    if profile.get("awd") and m.get("awd"):
        items["awd_oil"] = {"key": "awd_oil", "title": f"Öl der Allradkupplung ({m['awd']})", "kind": "service",
                            "interval_km": None, "interval_months": 36,
                            "hint": "Bei Haldex-Kupplungen alle 3 Jahre Öl wechseln (bei älteren Generationen auch den "
                                    "Filter). Siehe Serviceheft.", "source": m["awd"]}

    if m.get("extra_hint") and "seal" in items:
        items["seal"]["hint"] = _join(items["seal"].get("hint"), m["extra_hint"])

    out = []
    for pos, it in enumerate(items.values()):
        it = dict(it)
        it["position"] = pos
        out.append(it)
    return {"model": m["id"], "model_name": f"{m['make']} {m['name']}", "engine": eid, "gearbox": gid, "regime": rid,
            "fuel": fuel, "transmission": transmission, "body": body, "items": out, "removed": removed,
            "notes": notes, "disclaimer": DISCLAIMER}
