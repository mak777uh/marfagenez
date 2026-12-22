/-
CSLIB-PROBE · корневой модуль пилота.

Пилот проверяет, годится ли CSLib (leanprover/cslib, тег v4.36.0) как словарь для
формулировки наших утверждений. Критерии заморожены в `PREREG.md` ДО прогона;
результат — в `REPORT.md`. Пакет живёт вне `laws/` и на живое число теорем
проекта не влияет (см. `checks/theorem_count.py`: считаются `laws/Medium` и
`laws/Legacy`).
-/
import CslibProbe.P1
import CslibProbe.P2
import CslibProbe.P3
