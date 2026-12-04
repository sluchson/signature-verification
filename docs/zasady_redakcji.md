# Zasady redakcji tekstu pracy

Cel: tekst ma brzmieć jak napisany przez studenta, a nie przez model językowy. Treść merytoryczna się nie zmienia, zmienia się sposób pisania.

Źródła zasad, w kolejności ważności:
1. **uwagi promotora** (`literatura_pdf/Uwagi.docx`) — najważniejsze; przy każdej sprzeczności wygrywają,
2. wzór stylu: przykładowa praca inżynierska z WEII PRz, która przeszła kontrolę antyplagiatową (dalej: wzór),
3. poradnik Microsoft „Jak sprawić, by tekst AI brzmiał bardziej ludzko” (https://www.microsoft.com/pl-pl/copilot/ai-knowledge/humanize-ai-text), z którego biorę tylko rady pasujące do pracy dyplomowej,
4. zasady formatowania z `docs/formatowanie.md` i szablon WEII.

## 0. Uwagi promotora dotyczące tekstu (obowiązują przy redakcji)

- akapit = jedna odrębna myśl; zdania tworzące logiczny ciąg są w jednym akapicie, nie dzielić tekstu na akapity w przypadkowych miejscach,
- skróty (poza powszechnie znanymi) przy pierwszym użyciu z rozwinięciem w nawiasie; obcojęzyczne: rozwinięcie kursywą i polskie tłumaczenie, np. NTP (ang. *Network Time Protocol* – protokół synchronizacji czasu); wykaz skrótów na początku pracy,
- odwołania do wzorów w nawiasie; odwołania do rysunków, tabel, wzorów nigdy wpisane na sztywno (u nas zawsze `\ref`),
- nazwy własne (zmienne, klasy, pliki itp.) inną czcionką (u nas `\texttt{}`),
- bez jednoliterowych spójników na końcu linii (u nas tylda: `w~`, `i~`, `z~`, `a~`, `o~`, `u~`),
- spacje po , . ; : ) ] }, przed ( [ {, bez spacji przed ? i !; po dwukropku mała litera (poza nazwami własnymi),
- polskie cudzysłowy „…” (u nas ,,…''), nie dotyczy kodu,
- wypunktowanie: punkty kończone przecinkiem zaczynają się małą literą, kończone kropką — wielką,
- przecinek przed całym wyrażeniem „w którym”, „dla których”, „na których” itd.; przecinek oddziela zdania podrzędnie złożone, nie stawiać go bezmyślnie przed „który”,
- uważać na pisownię „nie-” razem/rozdzielnie (z imiesłowami przymiotnikowymi razem, np. „niekorzystająca”),
- tytuły rozdziałów i podrozdziałów bez kropki,
- nie tworzyć numerowanych podrozdziałów z 1–2 akapitów (zamiast tego pogrubiony tytuł bez numeru, u nas `\subsubsection*`), nie zostawiać pojedynczego podrozdziału na danym poziomie.

Uwagi promotora dotyczące formatowania, które różnią się od obecnego ustawienia pracy (szablon WEII) — do zmiany w osobnym kroku, po redakcji tekstu i po potwierdzeniu:
- Wstęp i Podsumowanie zwykle bez numeru rozdziału (teraz numerowane),
- podpisy rysunków i tabel czcionką pochyłą 10 pt (teraz prostą, mniejszą), odwołania do nich w tekście też pochyłą,
- format literatury: tytuł w cudzysłowie, „s.” zamiast „str.”,
- tytuły rozdziałów czcionką bezszeryfową (np. Arial).
Marginesy, wcięcie akapitu i interlinia zostają według wydziału, bo promotor sam pisze, że trzeba uwzględnić wymagania wydziału.

## 1. Czego nie wolno zmieniać

- liczb, wyników, nazw plików, nazw zmiennych, wzorów, tabel, rysunków, listingów kodu,
- etykiet i odwołań (`\label`, `\ref`, `\cite`),
- znaczenia zdań: żadnych nowych faktów, żadnych nowych twierdzeń wymagających źródła,
- zastrzeżeń i ograniczeń (np. „hipotezy nie sprawdzono”, „wynik może być nieznacznie optymistyczny”) — zostają wszystkie.

Cytowania:
- każde `\cite` zostaje przy twierdzeniu, które to źródło popiera,
- przy łączeniu dwóch zdań w jedno cytowanie nie może zacząć obejmować treści z innego źródła albo własnych obserwacji,
- można usunąć powtórzone `\cite` tego samego źródła w kolejnych zdaniach jednego akapitu tylko wtedy, gdy z tekstu jasno wynika, że cały akapit opisuje tę samą pracę (np. „W pracy \cite{x} ...” na początku akapitu).

## 2. Styl ze wzoru — co stosować

### Forma
- forma bezosobowa, jak we wzorze: „przedstawiono”, „zastosowano”, „sprawdzono”, „wykorzystano”, „przyjęto”; bez „ja”, „my”, „autor” (poza obowiązkowym „Autor za własny wkład pracy uważa: …”),
- bez uczłowieczania sieci: nie „sieć widzi / patrzy / wie”, tylko „na wejściu sieci jest”, „sieć otrzymuje”, „model nie był trenowany na …”.

### Zdania
- różna długość zdań: obok krótkich zdań dłuższe zdania złożone. Liczby kontrolne: wzór ma średnio ok. 22 słowa na zdanie przy dużym rozrzucie (odch. std. ok. 12), obecny tekst pracy ok. 17 słów przy małym rozrzucie (ok. 7) — tekst jest zbyt równy,
- łączyć krótkie zdania, które opisują jedną myśl, w zdania złożone: przyczyna i skutek („…, dzięki czemu …”, „…, przez co …”, „…, co …”), kontrast („…, natomiast …”, „…, podczas gdy …”), uzupełnienie („…, przy czym …”),
- nie zaczynać kolejnych zdań tym samym słowem ani tą samą budową (np. trzy zdania pod rząd zaczynające się od „Sieć …” lub „Dla …”),
- czasowniki zamiast rzeczowników: „przeanalizowano” zamiast „dokonano analizy”, „porównano” zamiast „przeprowadzono porównanie”, „zdecydowano” zamiast „podjęto decyzję”.

### Słowa łączące
- obecny tekst nadużywa „więc” (45 razy, we wzorze 10) i prawie nie używa „natomiast” (2 razy, we wzorze 22),
- stosować wymiennie: natomiast, jednak, przy tym, zatem, dzięki temu, z tego względu, w przypadku, podczas gdy, tym samym, a więc,
- to samo słowo łączące najwyżej raz w akapicie (poza „i”, „a”, „oraz”).

### Akapity
- akapit rozwija jedną myśl, zwykle 3–7 zdań,
- pierwsze zdanie wprowadza temat akapitu,
- tam, gdzie to naturalne, ostatnie zdanie wiąże opisany fakt z niniejszą pracą („W niniejszej pracy …”, „Z punktu widzenia niniejszej pracy …”, „W proponowanym rozwiązaniu …”) — jak we wzorze, ale nie w każdym akapicie,
- decyzje projektowe z uzasadnieniem w jednym zdaniu („Wybór … wynikał zarówno z …, jak i z …”).

### Komentarz autora
- wzór zawiera oceny w formie bezosobowej: „Warto podkreślić, że …”, „Szczególne znaczenie ma …”, „Interesującym okazało się …”. Używać oszczędnie: każdy taki zwrot najwyżej raz na podrozdział, bo nadużyte brzmią sztucznie.

### Rysunki, tabele, listingi
- przed elementem zdanie wprowadzające z odwołaniem („przedstawiono na rys.~…”, „zestawiono w~tabeli~…”, „przedstawiono na listingu~…”),
- po elemencie akapit, który go omawia (konkretne wartości, linie kodu), a nie tylko powtarza podpis.

## 3. Czego unikać (cechy tekstu pisanego przez AI)

- myślniki jako ozdobnik w środku zdania (`---`, `--` w tekście): zastąpić przecinkiem, dwukropkiem albo nowym zdaniem; myślnik zostaje tylko w zakresach liczb (np. 1--2) i w wykazie skrótów,
- „Po pierwsze …, po drugie …”, wyliczanki po trzy przymiotniki, zdanie-podsumowanie na końcu każdego akapitu („Oznacza to, że …”, „To pokazuje, że …”),
- powtarzane zwroty: „dodatkowo”, „ponadto”, „co więcej”, „warto zauważyć”, „należy podkreślić”, „kluczowy”, „odgrywa kluczową rolę”, „w kontekście”, „kompleksowy”, „nowatorski”, „w dzisiejszym świecie”,
- wypełniacze: „w celu”, „w zasadzie”, „po prostu”, „tak naprawdę”,
- ogólniki bez konkretów — zamieniać na liczby i fakty, które już są w pracy,
- każde zdanie tej samej długości i budowy.

Rady z poradnika, których NIE stosuję, bo nie pasują do pracy dyplomowej: anegdoty i historie osobiste, pytania retoryczne, zwracanie się do czytelnika („ty”, „my”), język emocjonalny i zmysłowy, nagłówki co kilka akapitów.

## 4. Listingi kodu (wzór)

- numerowane, z podpisem nad kodem: „Listing 4.1. Opis” (`caption` i `label` w `lstlisting`, styl z szablonu WEII),
- z numerami linii,
- krótkie fragmenty, ok. 5–20 linii, jeden fragment na jedną omawianą rzecz,
- przed listingiem zdanie „… przedstawiono na listingu~\ref{…}”, po listingu akapit omawiający konkretne linie lub wartości,
- kod kopiowany wprost z repozytorium, bez komentarzy (zasada projektu), linie do ok. 75 znaków.

## 5. Sposób pracy

1. Redakcja rozdział po rozdziale, każdy rozdział osobno do przejrzenia.
2. Przed i po redakcji rozdziału automatyczne sprawdzenie, że nie zmieniły się: zbiór liczb w tekście, zbiór kluczy `\cite`, zbiór odwołań `\ref` i etykiet `\label`. Każda różnica musi być wyjaśniona.
3. Kompilacja pracy po każdym rozdziale, bez nowych błędów i ostrzeżeń.
4. Zmiany idą do gita osobnym commitem na rozdział, żeby łatwo było cofnąć.
5. Po redakcji Maciej czyta rozdział i poprawia po swojemu — redakcja nie zastępuje jego własnych poprawek.

## 6. Odwołania do literatury

Zasady według wzoru, z pierwszeństwem uwag promotora. Liczby kontrolne: wzór ma ok. 24 odwołania na ok. 40 stron tekstu, zwykle jedno na akapit; obecna praca ma 113 odwołań, w rozdziale 2 średnio prawie 3 na akapit, czyli odwołanie prawie po każdym zdaniu.

- numeracja [n] w kolejności pierwszego odwołania, jak dotąd,
- odwołanie na końcu zdania lub fragmentu, którego dotyczy, przed kropką,
- jedno odwołanie na jedną porcję informacji z danego źródła: gdy kolejne zdania akapitu streszczają to samo źródło, wskazuje się je raz, najlepiej wprost w pierwszym zdaniu („W pracy~\cite{x} …”, „Autorzy zbioru~\cite{x} podają, że …”, „Według przeglądu~\cite{x} …”), a dalsze zdania piszę tak, żeby było jasne, że to nadal to samo źródło („Autorzy …”, „W tej samej pracy …”); bez powtarzania odwołania w każdym zdaniu,
- odwołania wplecione w zdanie, z nazwiskiem autora lub rodzajem źródła („Jain i in.~\cite{x} określają …”, „Dokumentacja biblioteki~\cite{x} wskazuje …”), stosowane na zmianę z odwołaniem na końcu zdania,
- przy ponownym nawiązaniu do już przywołanej pracy odwołanie powtarza się („według tych samych autorów~\cite{x}”), żeby czytelnik nie musiał szukać numeru wcześniej,
- kilka źródeł dla jednego twierdzenia: jedno odwołanie z kilkoma numerami, np. [3, 4] (`\cite{a,b}`),
- własne obserwacje i wnioski wyraźnie oddzielone od streszczenia źródła („W niniejszej pracy …”, nowy akapit), żeby nie wyglądały na treść źródła,
- rysunki i tabele opracowane na podstawie źródła: odwołanie w podpisie,
- każda pozycja literatury przywołana w tekście co najmniej raz,
- format spisu literatury: decyduje promotor (tytuł w cudzysłowie, „s.”), a nie wzór (format WEII bez cudzysłowu, „str.”); zmiana w kroku formatowania.

Bezpieczeństwo: przy przebudowie odwołań każde zdanie, które traci własne odwołanie, musi nadal jednoznacznie należeć do streszczenia tego samego źródła. Do weryfikacji powstaje zestawienie: zdanie w pracy → źródło → strona i fragment w PDF.
