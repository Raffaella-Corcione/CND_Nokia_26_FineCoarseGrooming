"""Parametri del PDF (sez. 2.1 e 3)."""
CBAND_GHZ = 4800.0
# (rate Gb/s, spacing GHz, reach km): tabella del PDF (sez. 3.3) per lightpath da 100 a 500G.
# Un rate puo' avere piu' formati (300G: 100 GHz/4700 km e 50 GHz/100 km): si usa il piu' stretto che copre il cammino.
FORMATS = [(100, 50, 3000), (200, 50, 900), (300, 50, 100), (300, 100, 4700), (400, 100, 2500), (500, 100, 1300)]
MAX_RATE = 500                     # rate massimo di un lightpath (Gb/s)
OT_CAP = 500                       # Gb/s riservati sull'OTN2 da ogni transponder
OTN1 = dict(odus=100, cap=1200, ports=70)
OTN2 = dict(odus=100, cap=12000, ports=70)
K_OTN1 = 10                        # max switch OTN1 per nodo

SLOT_GHZ = 50.0                    # griglia fissa: 96 slot da 50 GHz (sez. 3.2)
K_PATHS = 3                        # cammini fisici candidati per coppia
BLOCK_THRESHOLDS = (0.005, 0.01, 0.05)
