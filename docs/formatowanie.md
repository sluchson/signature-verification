# Zasady formatowania pracy

Dwa źródła zasad:
- szablon wydziałowy WEII (`praca/weiiszablon.sty`)
- uwagi od promotora (`literatura_pdf/Uwagi.docx`), ogólne, pisane pod Worda

O formatowaniu (marginesy, czcionki, podpisy) decyduje formatka wydziałowa (mail promotora, grudzień 2026). Uwagi promotora stosuję do języka i struktury pracy.

## Różnice między promotorem a szablonem WEII (stan: grudzień 2026)
- marginesy: promotor góra/dół 2,5 cm, boki 2 cm; WEII lustrzane 2 cm + 1,5 cm na oprawę → zostaje WEII (promotor: „należy uwzględnić wymagania narzucone na wydziale”)
- wcięcie akapitu: promotor ok. 8 mm; WEII 1,25 cm → zostaje WEII (jak wyżej)
- podpisy rysunków, tabel i listingów → według formatki wydziałowej: 9 pkt, bez kursywy (promotor: o formatowaniu decyduje formatka)
- odwołania do rysunków, tabel i listingów w tekście → zwykłą czcionką (`rys.~\ref{...}`)
- Wprowadzenie i Podsumowanie → według promotora: bez numeru (`\section*` i `\addcontentsline`); pozostałe rozdziały mają numery 1–5
- format literatury → według promotora: tytuł w cudzysłowie ,,…'', „s.” zamiast „str.”
- czcionki → według formatki: cały tekst, tytuły i wzory w Latin Modern (szablon ładuje `lmodern`), nazwy własne (`\texttt`) i kod w Latin Modern Mono; napisy na wykresach też w Latin Modern (`notebooks/czcionki/`)
- `weiiszablon.sty` bez zmian, wszystkie zmiany są w preambule `Praca_inzynierska_Pereslucha.tex` (do grudnia 2026 plik nazywał się `weiiszablon.tex`)

## Zasady promotora, które stosuję (zgodne z WEII)
- 12 pkt, interlinia 1,5, rozdziały od prawej strony
- podpis rysunku pod rysunkiem, podpis tabeli nad tabelą
- przed rysunkiem, tabelą i wzorem akapit, który się do nich odwołuje
- odwołania przez `\ref`, nigdy wpisane na sztywno; do wzorów w nawiasie: `(\ref{...})`
- skrót przy pierwszym użyciu z rozwinięciem: SKRÓT (ang. *rozwinięcie* -- tłumaczenie), do tego wykaz skrótów na początku pracy
- nie robić numerowanych podrozdziałów z 1–2 akapitów, zamiast tego `\subsubsection*{}` (pogrubiony tytuł bez numeru i bez spisu treści)
- nie robić pojedynczego podrozdziału na danym poziomie (np. samo 4.1 bez 4.2)
- nazwy własne (pliki, zmienne, funkcje) w `\texttt{}`
- jednoliterowe spójniki z tyldą (`w~`, `i~`, `z~`, `a~`, `o~`, `u~`)
- polskie cudzysłowy ,,…'', przecinek w liczbach dziesiętnych
- w wypunktowaniu: punkty z przecinkiem zaczynam małą literą, ostatni kończę kropką
- bez kropki na końcu tytułów
- przecinek przed całym „w którym”, „dla których” itd., nie w środku

## Znalezione błędy
- październik 2026: tekst był w Latin Modern zamiast Times, bo szablon ładuje `lmodern` po `mathptmx`; poprawione w `weiiszablon.tex` (zmiana `\rmdefault` i czcionek matematycznych), `weiiszablon.sty` bez zmian
- październik 2026: rysunki `cedar_przyklad.png` i `tlo_histogram.png` (wtedy notebook 01, teraz 04) nie były w Times, a podpisy osi na histogramie miały w pracy ok. 7,7 pkt; poprawione (Times New Roman, 8–9 pkt, rozmiar dopasowany do szerokości w pracy, 300 dpi)
- grudzień 2026: po mailu promotora powrót do formatki: Latin Modern w całej pracy i na rysunkach, podpisy 9 pkt bez kursywy, odwołania zwykłą czcionką

## Do zrobienia przed oddaniem każdej wersji
- wydrukować, przeczytać na papierze
- dać komuś do sprawdzenia pod kątem językowym
