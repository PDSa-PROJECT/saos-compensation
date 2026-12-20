# Brakujące opisy do raportu marimo

Każdy blok poniżej to osobny plik. Ścieżka jest względna do katalogu głównego repozytorium. Treść między liniami ===== wklej do pliku o podanej nazwie (kodowanie UTF-8).

## PLIK: `data_report/txt/2026-12-12_17-36-44Z_s3_find_targets_1999-04-08_to_2026-11-19/amounts_over_time.md`
=====
Mediana dodatniej kwoty nominalnie rośnie z 20 000 zł w 2012 r. do ok. 29 600 zł w 2014 r., potem spada do ok. 13 100 zł w 2020 r., a w latach 2021–2026 waha się między ok. 16 000 a 30 700 zł. Po przeliczeniu na ceny z 2025 r. (wskaźnik CPI GUS) spadek jest wyraźniejszy: z ok. 45 900 zł w 2014 r. do ok. 18 800–24 500 zł w latach 2017–2023. Kwoty zasądzane w późniejszych latach nie nadążają więc za inflacją: w cenach stałych mediany z lat 2013–2015 są wyższe niż w którymkolwiek późniejszym roku.

Nie wiadomo, czy ten spadek oznacza zmianę praktyki sądów, czy zmianę składu zbioru. Liczba dodatnich kwot maleje z 2 116 w 2016 r. do 280 w 2025 r., więc mediany z ostatnich lat opierają się na kilkuset wyrokach i zależą od tego, które sądy publikowały orzeczenia w danym roku. Pojedyncze skoki, np. 30 650 zł w 2024 r. przy 375 kwotach, mogą wynikać z samego składu próby. Lata z mniej niż 30 dodatnimi kwotami pominięto, a dla 2026 r. nie ma jeszcze opublikowanego wskaźnika CPI.

Dla modelu wynika z tego, że kwot z różnych lat nie można porównywać wprost. Zmienną celu warto wyrazić w cenach stałych, a rok wyroku uwzględnić jako cechę. Przy podziale na zbiór uczący i testowy trzeba też sprawdzić, czy błąd modelu nie rośnie dla najnowszych wyroków, których w zbiorze jest najmniej.
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/5_feature_outcomes.md`
=====
Basal przyjmuje opis przyczyny szkody w 34 wyrokach, opis szkody w 21, a opis ograniczeń w 12. Dla przyczyny i szkody częściej odrzuca wskazany fragment, niż go w ogóle nie znajduje: odrzucenia dotyczą 44 i 52 wyroków, a brak fragmentu 22 i 27. Wszystkie przyjęte opisy mają przy tym status „przyjęty z niską pewnością”; żaden nie uzyskał najwyższej oceny.

Najczęstsze powody odrzucenia to fragment, który nie odpowiada na pytanie (20 opisów przyczyny, 14 opisów szkody), oraz niska pewność albo brak pewności, że fragment opisuje fakty, a nie np. stanowisko strony (łącznie 20 opisów przyczyny i 26 opisów szkody). Dziesięć opisów szkody odrzucono, bo zdanie zawiera kwotę pieniężną: sądy często opisują krzywdę w tym samym zdaniu co kwotę, a reguła chroniąca przed wyciekiem informacji o wyniku usuwa wtedy cały fragment. Ryzyko ujawnienia wyniku sprawy było powodem odrzucenia tylko w 8 przypadkach.

Ograniczeń nie znaleziono w 70 wyrokach. Sądy rzadko opisują wprost, jakie czynności stały się dla poszkodowanego utrudnione albo niemożliwe, więc ta cecha będzie w większości wyroków pusta niezależnie od jakości ekstrakcji.
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/5_intro.md`
=====
Rozdział 5 i podrozdziały 6.1–6.2 opisują próbę 100 wyroków ze zbioru find_targets z 12 grudnia 2026 r. To ta sama losowa próba wyroków z dodatnią kwotą, której poprawność oceniono ręcznie w 4.7. Wyroki pochodzą z lat 2012–2025. Ekstrakcję cech oceniono najpierw na tej próbie, ponieważ dla tych wyroków znana jest prawidłowa kwota, co pozwala później zestawić jakość kwoty i cech na tych samych wyrokach.

Cechy tekstowe odczytał model Basal w sposób opisany w 3.2.2: najpierw wskazał cytaty odpowiadające na trzy pytania (przyczyna szkody, szkoda, ograniczenia), a następnie sam ocenił, czy cytat opisuje fakty, odpowiada na pytanie i dotyczy osoby dochodzącej roszczenia. Cytaty poniżej progu oraz zdania z kwotą pieniężną zostały odrzucone.

Skład próby różni się od całego zbioru. Próba obejmuje 45 wyroków sądów rejonowych, 43 okręgowych i 12 apelacyjnych, czyli sądy apelacyjne stanowią w niej 12%, a w całym zbiorze ok. 33% (zob. 4.2). Wynika to z losowania wyłącznie spośród wyroków z dodatnią kwotą, ponieważ sądy odwoławcze często nie zasądzają nowej kwoty (zob. 4.5). Wyniki tego rozdziału mogą więc być lepsze niż dla całego zbioru, w którym udział wyroków apelacyjnych jest większy.
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/5_record_flow.md`
=====
Ze 100 wyroków do zbioru analitycznego trafia tylko 21. W 27 wyrokach Basal nie wskazał żadnego fragmentu o szkodzie. Największy ubytek następuje jednak w kolejnym kroku: z 73 wskazanych fragmentów kontrolę przechodzi 21, a 52 zostają odrzucone, bo model uznał je za nie dość pewne ustalenia faktyczne, niezwiązane z pytaniem, zawierające kwotę albo grożące ujawnieniem wyniku sprawy (szczegóły w 5.2). Ostatni krok nie usuwa już żadnego wyroku, ponieważ próbę losowano spośród wyroków z ustaloną kwotą.

Wszystkie te kroki to selekcja wprowadzona w pracy, a nie przez źródło. Gdyby taki odsetek utrzymał się w całym zbiorze, sam Basal zmniejszyłby go mniej więcej pięciokrotnie i zostawiłby głównie wyroki z obszernymi, wyraźnie opisanymi ustaleniami faktycznymi. Takie wyroki mogą dotyczyć innych spraw niż przeciętne, np. poważniejszych krzywd, co omówiono w rozdziale 8. Ten ubytek był powodem dodatkowej recenzji cech modelem językowym (zob. 6.3).
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/6_features_per_judgment.md`
=====
Po ekstrakcji samym modelem Basal 56 ze 100 wyroków nie ma żadnej cechy tekstowej, 28 ma jedną, 9 dwie, a tylko 7 wszystkie trzy. Model uczony na tak odczytanych cechach dostawałby dla większości wyroków puste opisy, więc jego prognozy opierałyby się głównie na metadanych sądu i roku. To kolejny argument za recenzją cech opisaną w 6.3.
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/6_intro.md`
=====
Eksploracja próby 100 wyroków po ekstrakcji modelem Basal daje dwa ustalenia ważne dla modelu: kwoty rozciągają się na kilka rzędów wielkości (6.1), a sam Basal zachowuje bardzo mało cech tekstowych (6.2). Próba obejmuje tylko wyroki z dodatnią kwotą, więc nie ma w niej kwot 0 zł. Kwoty są odczytane automatycznie i według oceny ręcznej ok. jedna czwarta z nich jest błędna (zob. 4.7).
=====

## PLIK: `data_report/txt/2026-12-18_15-12-18Z_local_extract_features_2012-10-25_to_2025-07-01/6_target_amounts.md`
=====
Kwoty w próbie wynoszą od 100 zł do ok. 356 tys. zł. Prawie połowa (47 wyroków) nie przekracza 20 tys. zł, a co szósta przekracza 100 tys. zł. Rozkład jest silnie prawoskośny: przedziały na wykresie są coraz szersze, a mimo to wyroków w kolejnych przedziałach powyżej 50 tys. zł nie ubywa szybko.

Najniższe kwoty, od 100 do kilku tysięcy złotych, to w dużej części nawiązki i obowiązki naprawienia szkody orzekane w sprawach karnych, a wszystkie kwoty powyżej 100 tys. zł pochodzą z wyroków cywilnych. Zmienna celu łączy więc świadczenia z dwóch różnych rodzajów postępowań.

Dla modelu wynikają z tego trzy wnioski. Pierwiastek błędu średniokwadratowego (RMSE) będzie zdominowany przez nieliczne wysokie kwoty, dlatego model warto uczyć na logarytmie kwoty i podawać także błąd względny. Rodzaj postępowania (karne albo cywilne) powinien być cechą modelu albo podstawą do osobnych modeli. Wreszcie część wysokich kwot obejmuje kilka świadczeń dla kilku osób (zob. 7.1), więc kwota na jednego uprawnionego może być lepszą zmienną celu niż suma.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/6_review_by_court.md`
=====
Recenzja poprawia dopuszczenie na wszystkich szczeblach: w sądach rejonowych z 27% do 89% (40 z 45 wyroków), w okręgowych z 19% do 91% (39 z 43), a w apelacyjnych z 8% do 75% (9 z 12). Wyroki sądów apelacyjnych mają najniższy odsetek dopuszczenia zarówno przed recenzją, jak i po niej. Prawdopodobnie wynika to z tego, że sąd odwoławczy często nie opisuje faktów od nowa, tylko odwołuje się do ustaleń sądu pierwszej instancji.

Różnicę trzeba traktować ostrożnie, bo w próbie jest tylko 12 wyroków apelacyjnych. Jeżeli jednak się potwierdzi, filtr opisu szkody będzie usuwał wyroki apelacyjne częściej niż pozostałe i zmieni skład zbioru, a nie tylko jego liczebność.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/6_review_completeness.md`
=====
Po recenzji opis przyczyny szkody i opis szkody ma po 88 wyroków (wcześniej 34 i 21), a opis ograniczeń 63 (wcześniej 12). Liczba wyroków dopuszczonych do zbioru analitycznego rośnie z 21 do 88, czyli ponad czterokrotnie. Bez opisu szkody zostaje 12 wyroków.

Jeżeli ten wynik utrzyma się w całym zbiorze, warunek dopuszczenia przestanie być głównym źródłem ubytku rekordów, a cechy tekstowe będą dostępne dla zdecydowanej większości wyroków. Opis ograniczeń pozostaje najsłabiej wypełnioną cechą: brakuje go w ok. jednej trzeciej wyroków, więc model musi obsługiwać jego brak.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/6_review_intro.md`
=====
Od podrozdziału 6.3 analizowane są te same 100 wyroków po drugim kroku ekstrakcji: cechy wskazane przez Basal przejrzał model językowy Claude Sonnet, który mógł zachować cytat, zmienić go na inny fragment wyroku, dodać cytat tam, gdzie Basal go nie znalazł lub odrzucił, albo usunąć cytat. Cechą nadal może być wyłącznie dosłowny fragment wyroku z zapisaną pozycją w tekście, a zdania z kwotą pieniężną są wykluczone tak samo jak wcześniej (zob. 7.3).

[DO UZUPEŁNIENIA PRZEZ ZESPÓŁ: jedno zdanie o tym, jakie instrukcje dostał model przy recenzji, np. te same trzy pytania co Basal, i czy widział decyzje Basala.]

Recenzja wyraźnie zwiększa kompletność cech (6.3) i liczbę dopuszczonych wyroków. Jej poprawności nie sprawdzono jeszcze ręcznie: zgodność dwóch modeli nie oznacza, że cytaty są trafne (zob. 7.2).
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/7_amount_accuracy.md`
=====
Odczyt kwoty jest najmniej trafny w wyrokach sądów apelacyjnych: poprawna jest tam tylko 2 z 12 kwot (17%, przedział ufności 5–45%). W sądach okręgowych poprawnych jest 74% kwot (32 z 43), a w rejonowych 93% (41 z 44). Ten sam obraz daje podział według instancji: w wyrokach pierwszej instancji poprawnych jest 87% kwot (69 z 79), a w wyrokach drugiej instancji 30% (6 z 20).

Przedziały ufności są szerokie, bo grupy są małe, ale nawet górna granica dla sądów apelacyjnych (45%) jest wyraźnie niższa od dolnej granicy dla sądów rejonowych (82%). Błędy skupiają się więc w jednej grupie wyroków, czyli spełnia się jeden z warunków, które według planu analiz (pkt 2) podważałyby przydatność zbioru. Główną przyczyną jest odczyt kwoty z uzasadnienia, w którym sąd odwoławczy przytacza kwoty z wcześniejszego etapu sprawy (zob. 4.7 i 8.1). Przed uczeniem modelu kwotę w wyrokach drugiej instancji trzeba odczytywać tylko z sentencji wyroku odwoławczego albo te wyroki pominąć. Kwot 0 zł nie oceniano.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/7_intro.md`
=====
Do głównej analizy wchodzą trzy rodzaje zmiennych.

- **Kwota zadośćuczynienia (zmienna celu)** to łączna kwota świadczenia głównego przyznanego w danym wyroku, zsumowana dla wszystkich uprawnionych, bez odsetek, kosztów procesu, rent i kwot wypłaconych wcześniej. Wyrok oddalający powództwo w całości ma kwotę 0 zł, a wyrok sądu odwoławczego, który nie zasądza nowej kwoty, nie ma kwoty i jest odrzucany. W ocenie ręcznej przyjęto, że kwota obejmuje całe świadczenie główne zasądzone w wyroku, także odszkodowanie zasądzone obok zadośćuczynienia, a w sprawach karnych także nawiązkę i obowiązek naprawienia szkody na rzecz pokrzywdzonego. Ten przypadek graniczny trzeba jeszcze rozstrzygnąć w definicji, bo procedura automatyczna nie odróżnia tych świadczeń. Kwota jest odczytywana regułą na tekście i porównaniem z wzorcami (zob. 3.2.1) z sentencji, a gdy się nie uda, z uzasadnienia. Sentencję wyodrębniono we wszystkich 100 wyrokach próby (zob. 7.3).
- **Cechy tekstowe**: przyczyna szkody (zdarzenie, które ją wywołało), szkoda (rodzaj i rozmiar krzywdy) oraz ograniczenia (czynności, które stały się utrudnione albo niemożliwe). Wartością cechy jest dosłowny cytat z ustaleń faktycznych, a gdy nie da się ich wyodrębnić, z uzasadnienia. Uzasadnienie wyodrębniono w 96 ze 100 wyroków. Cytaty wskazuje model Basal, a następnie przegląda model językowy (zob. 6.3).
- **Metadane**: szczebel sądu i rok wyroku z metadanych SAOS, wielkość miejscowości sądu z rejestru GUGiK oraz liczba uprawnionych odczytana z sentencji.

Dotąd sprawdzono ręcznie poprawność kwoty na losowej próbie 100 wyroków (4.7, 7.1) oraz automatycznie zgodność cytatów z tekstem wyroku i brak kwot w cytatach (7.3). Nie sprawdzono jeszcze ręcznie, czy cytaty trafnie opisują przyczynę, szkodę i ograniczenia, ani nie porównano dwóch niezależnych koderów. Kolejnym krokiem będzie ręczne kodowanie próby cytatów i porównanie go z wynikiem obu modeli.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/7_quote_checks.md`
=====
Kontrole automatyczne potwierdzają, że wszystkie zapisane cytaty są dosłownymi fragmentami wyroku: każdy z 67 cytatów Basala i 239 cytatów po recenzji odpowiada dokładnie tekstowi wyroku w zapisanych pozycjach start/end. Żaden cytat nie zawiera kwoty pieniężnej, więc kwota nie trafia do cech wprost. Sentencję wyodrębniono we wszystkich 100 wyrokach, a uzasadnienie w 96.

Kontrole nie rozstrzygają natomiast, czy cytat odpowiada na pytanie o daną cechę i dotyczy osoby dochodzącej roszczenia, ani czy opis krzywdy pośrednio nie ujawnia wyniku sprawy, np. przez ocenę sądu, że krzywda była „znaczna”. Wyniki dotyczą też tylko próby 100 wyroków z dodatnią kwotą, w której wyroków apelacyjnych jest mniej niż w całym zbiorze (zob. 5).
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/7_review_agreement.md`
=====
Recenzja przede wszystkim uzupełnia cechy, a rzadko podważa wybór Basala. Cytat dodany przez model językowy w miejscu, gdzie Basal nie miał przyjętego cytatu, to najczęstszy wynik dla każdej cechy: 57 opisów przyczyny, 69 opisów szkody i 52 opisy ograniczeń. Cytat usunięty przez recenzję zdarza się tylko 6 razy na 300 porównań.

Tam, gdzie oba modele podały cytat, zgadzają się mniej więcej w połowie przypadków: identyczny cytat ma 17 z 31 opisów przyczyny, 10 z 19 opisów szkody i 5 z 11 opisów ograniczeń. Pozostałe cytaty recenzja zamieniła na inny fragment wyroku.

Duża liczba dodanych cytatów sugeruje, że kontrola stosowana przez Basal była zbyt surowa (zob. 5.2). Wykres pokazuje jednak tylko zgodność dwóch modeli, a nie trafność cytatów. Czy dodane i zmienione cytaty są poprawne, trzeba sprawdzić ręcznie na próbie.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/8_amount_errors.md`
=====
Spośród 99 ocenionych kwot 24 są błędne, a błędy idą w obu kierunkach i są duże.

- **Zaniżenie (10 wyroków).** W 6 z nich procedura bierze tylko jedną z kilku kwot, gdy sąd zasądza kilka świadczeń albo przyznaje je kilku osobom. W pozostałych bierze kwotę z innego fragmentu, np. żądanie strony albo podstawę naliczania odsetek. W połowie tych wyroków odczytana kwota jest niższa niż połowa prawidłowej, a w skrajnym przypadku wynosi 100 zł zamiast 7 600 zł. Te błędy pochodzą po równo z sentencji i z uzasadnienia.
- **Zawyżenie (5 wyroków).** Procedura bierze kwotę z wyroku pierwszej instancji, którą sąd odwoławczy obniżył, albo kwotę żądaną, albo dolicza koszty procesu. Odczytana kwota jest wtedy wyższa o 5% do ponad trzech razy.
- **Kwota tam, gdzie jej nie powinno być (9 wyroków).** W 6 wyrokach sąd odwoławczy nie zasądził nowej kwoty, a w 3 oddalił powództwo w całości, więc prawidłowa kwota wynosi 0 zł. Procedura przypisała im kwotę dodatnią z uzasadnienia. Te wyroki nie są widoczne na wykresie.

Kwoty zawyżone i przypisane niesłusznie pochodzą prawie wyłącznie z uzasadnienia (13 z 14 przypadków) i dotyczą głównie wyroków sądów odwoławczych. Wypełniają one zbiór kwotami z wcześniejszego etapu sprawy. Ponieważ błędy są rzędu kilkudziesięciu procent i więcej, a nie drobnym szumem, mogą znacząco zwiększyć błąd modelu. Ograniczenie odczytu do sentencji i sumowanie wszystkich świadczeń głównych powinno usunąć większość z nich (por. 91% poprawnych kwot z sentencji w 4.7).
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/8_inappropriate_uses.md`
=====
**Zastosowania niezalecane.** Zbiór nie nadaje się do:

- **szacowania typowych kwot zadośćuczynień w Polsce ani częstości ich zasądzania**, bo SAOS zawiera tylko część wyroków, a sądy okręgowe i apelacyjne są w nim nadreprezentowane;
- **opisu zmian praktyki sądów w czasie**, bo liczba i skład publikowanych wyroków zmieniają się z roku na rok, a po 2018 r. wyroków jest znacznie mniej;
- **porównywania sądów lub miejscowości**, bo z większości miejscowości pochodzi po kilka wyroków, a wielkość miejscowości jest powiązana ze szczeblem sądu;
- **analizy wyników postępowania odwoławczego**, bo apelacje bez nowego zasądzenia są odrzucane, a kwoty w wyrokach apelacyjnych są odczytywane najmniej trafnie;
- **twierdzeń przyczynowych**, np. że dany rodzaj krzywdy albo sąd powoduje wyższą kwotę, bo zbiór jest obserwacyjny, a cechy tekstowe pochodzą z uzasadnień pisanych już po rozstrzygnięciu;
- **wyceny konkretnego roszczenia bez weryfikacji przez prawnika**, bo kwoty i cechy są odczytywane automatycznie z błędem opisanym w 7.1 i 8.1.
=====

## PLIK: `data_report/txt/2026-12-18_15-23-08Z_local_extract_features_reviewed_2012-10-25_to_2025-07-01/8_intro.md`
=====
Wnioski mogą przesuwać następujące mechanizmy selekcji i błędu pomiaru.

- **Selekcja publikacyjna.** Sądy okręgowe i apelacyjne są w zbiorze nadreprezentowane względem rejonowych (zob. 4.2). Sądy okręgowe orzekają w pierwszej instancji w sprawach o wyższej wartości, więc typowe kwoty w zbiorze są prawdopodobnie wyższe niż w ogóle spraw. Bez danych o wszystkich wyrokach nie da się oszacować, o ile.
- **Odrzucenie wyroków bez kwoty.** Kwotę ustalono dla 40% wyroków (zob. 4.5), a apelacje bez nowego zasądzenia są odrzucane z definicji. Zbiór opisuje więc głównie kwoty zasądzone w pierwszej instancji lub zmienione w apelacji. Kierunek wpływu na kwoty nie jest znany.
- **Wymóg opisu szkody.** Sam Basal dopuszcza 21 ze 100 wyroków, a po recenzji 88 (zob. 6.3), przy czym wyroki apelacyjne odpadają częściej. Zbiór może nadreprezentować wyroki z obszernymi ustaleniami faktycznymi, a te mogą dotyczyć poważniejszych krzywd i wyższych kwot. Tego nie sprawdzono.
- **Błąd pomiaru kwoty.** Ok. 24% kwot w próbie jest błędnych, a błędy skupiają się w wyrokach drugiej instancji (zob. 7.1). Ich kierunek opisuje 8.1.
- **Zmiana kwot w czasie.** Mediany kwot w cenach stałych spadają po 2014 r., ale jednocześnie zmienia się liczba i skład publikowanych wyroków (zob. 4.6). Nie da się na razie oddzielić zmiany praktyki sądów od zmiany składu zbioru.
- **Niesprawdzone cechy tekstowe.** Cytaty po recenzji modelem językowym nie zostały ocenione ręcznie (zob. 7.2). Jeżeli model częściej myli się w określonym typie spraw, błąd ten przeniesie się do prognoz.
=====

