# Pluribus corpus stats (parsed from real hand histories)

Source: ~/Desktop/pluribus/pluribus_*.txt | 6-max 50/100 100bb | seat6=BTN.

```
FILES=92  HANDS_PARSED=10000

=== PLURIBUS PREFLOP ===
VPIP=26.4%  PFR=17.7%
RFI (raise-first-in) by position [raise% / limp% of unopened spots, n, avg open bb]:
  UTG RFI=18.3% limp= 0.1%  n= 1663  openbb avg=2.17 med=2.00
  MP  RFI=24.0% limp= 0.0%  n= 1331  openbb avg=2.18 med=2.12
  CO  RFI=30.6% limp= 0.0%  n= 1074  openbb avg=2.19 med=2.25
  BTN RFI=42.4% limp= 0.0%  n=  747  openbb avg=2.30 med=2.25
  SB  RFI=32.6% limp=29.0%  n=  420  openbb avg=2.42 med=2.50
  BB  RFI=  n/a limp=  n/a  n=    0  openbb avg=n/a med=n/a

Facing a SINGLE open (3bet/call/fold):
  n=4105  3bet= 7.3% call=18.9% fold=73.8%
  3bet to-amount bb: avg=9.89 med=9.50
  vs-open breakdown by position [flat% / 3bet% of spots, n]:
    UTG flat=100.0% 3bet= 0.0% n=    2  (=0% of all flats)
    MP  flat= 3.3% 3bet= 5.4% n=  335  (=1% of all flats)
    CO  flat= 5.1% 3bet= 6.3% n=  585  (=4% of all flats)
    BTN flat=10.7% 3bet= 6.8% n=  871  (=12% of all flats)
    SB  flat=13.9% 3bet= 7.6% n= 1148  (=21% of all flats)
    BB  flat=41.3% 3bet= 8.3% n= 1164  (=62% of all flats)

=== PLURIBUS POSTFLOP ===
Flop c-bet (as PF aggressor): 53.3%  (n=841)
Flop donk bets (count): 9   Flop check-raises (count): 35
  flop bet-size/pot  n=570 avg=0.99 med=0.71
    0.20-0.34=9%  0.45-0.55=9%  0.55-0.70=24%  0.70-0.90=25%  0.90-1.10=2%  1.10-1.60=17%  1.60-2.20=8%
  turn bet-size/pot  n=365 avg=0.90 med=0.67
    0.20-0.34=17%  0.34-0.45=15%  0.45-0.55=8%  0.55-0.70=15%  0.70-0.90=13%  0.90-1.10=4%  1.10-1.60=12%  1.60-2.20=10%
  river bet-size/pot  n=262 avg=1.11 med=0.80
    0.45-0.55=12%  0.55-0.70=24%  0.70-0.90=21%  0.90-1.10=13%  1.10-1.60=13%  1.60-2.20=10%

=== OPPONENTS (aggregate, 5 pros) for contrast ===
RFI by position [raise% / limp%]:
  UTG RFI=17.8% limp= 0.3% n=  8337 openbb~2.19
  MP  RFI=20.8% limp= 0.2% n=  6854 openbb~2.18
  CO  RFI=30.3% limp= 0.1% n=  5347 openbb~2.21
  BTN RFI=43.4% limp= 0.0% n=  3724 openbb~2.38
  SB  RFI=32.7% limp=24.9% n=  2118 openbb~2.92
  BB  RFI=  n/a limp=  n/a n=     0 openbb~n/a
Facing single open: 3bet= 7.9% call=19.3% fold=72.8% (n=20265)
Flop c-bet: 51.4% (n=4037)
```
