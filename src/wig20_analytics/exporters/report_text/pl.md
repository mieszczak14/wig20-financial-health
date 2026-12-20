---
title: Raport o kondycji finansowej spółek WIG20
subtitle: Dziesięć lat i bieżący rok na tle dwudziestu spółek indeksu WIG20
eyebrow: Raport menedżerski · Edycja {fy}
author: Igor Mieszczakowski · BI Developer & Data Analyst
author_links: github.com/mieszczak14 · linkedin.com/in/igor-mieszczakowski
date_line: Dane do {data_through}
disclaimer_title: Zastrzeżenie
disclaimer: Raport ma charakter wyłącznie informacyjny i nie stanowi rekomendacji inwestycyjnej. Dane pochodzą z publicznych sprawozdań spółek oraz z danych rynkowych według stanu na {data_through}. Kod analizy jest otwartym oprogramowaniem na licencji MIT.
toc: Spis treści
figure: Rysunek
table: Tabela
source: Źródło
source_default: Sprawozdania spółek (ESEF i raporty roczne), GPW Benchmark, Yahoo Finance (notowania, użyte lokalnie, bez redystrybucji), NBP, Eurostat, GUS; WIG20 Analytics {package_version}
header: Raport o kondycji finansowej spółek WIG20
page: Strona
---

# Streszczenie menedżerskie

Raport ocenia kondycję finansową spółek z indeksu WIG20 w ujęciu dziesięcioletnim i od początku bieżącego roku. Analiza obejmuje spółki niefinansowe (liczba: {n_corporates}) oraz instytucje finansowe (liczba: {n_financials}), opiera się na skonsolidowanych sprawozdaniach MSSF za rok obrotowy {fy} i na danych rynkowych do {data_through}.

[[kpis]]

Kafelki powyżej podsumowują rok obrotowy {fy}. Mediany dla spółek niefinansowych liczymy z {n_corp_fy} spośród {n_corporates} spółek, które mają dane za ten rok, a luki wymieniamy w rozdziale o metodyce. Spółki niefinansowe i instytucje finansowe oceniamy osobno, ponieważ banku, ubezpieczyciela ani windykatora nie da się czytać przez EBITDA, dług netto czy wskaźnik bieżącej płynności.

Najważniejsze wnioski są następujące.

- Mediana ROE spółek niefinansowych odbiła do {roe_med} w {fy} roku z {roe_med_prev} rok wcześniej, ale wciąż jest poniżej szczytu z {roe_med_peak_year} roku ({roe_med_peak}). Dziesięcioletnie minimum, {roe_med_low}, przypadło na {roe_med_low_year} rok.
- Instytucje finansowe wyprzedziły spółki niefinansowe: mediana ROE wynosi {fin_roe_med} wobec {roe_med}, a w {first_fy} roku było to {fin_roe_med_first}. Zmianę napędzają banki, u których mediana marży odsetkowej netto sięga {bank_nim_med}.
- Tworzenie wartości jest nierówne. W {n_roic_above_wacc} z {n_roic_spread} spółek, dla których da się policzyć spread, ROIC przewyższa koszt kapitału, a mediana spreadu wynosi {roic_minus_wacc_med}. Najniżej plasuje się {spread_bottom_name} ({spread_bottom}).
- Bilanse są ostrożne. Mediana długu netto / EBITDA to {net_debt_to_ebitda_med}, liczba spółek z gotówką netto wynosi {n_net_cash}, a liczba spółek powyżej trzykrotności EBITDA: {n_nd_ebitda_above_3}. Najbardziej zadłużony jest {nd_ebitda_top_name} ({nd_ebitda_top}).
- MSSF 16 najmocniej zmienia obraz spółek z dużą liczbą leasingów. Po korekcie o leasing mediana marży EBITDA spada z {ebitda_margin_med} do {ebitda_margin_med_la}, a mediana długu netto / EBITDA z {net_debt_to_ebitda_med} do {net_debt_to_ebitda_med_la}.
- Radar wczesnego ostrzegania najczęściej wskazuje {ew_max_name}: {ew_max} z siedmiu sygnałów. Liczba spółek z trzema lub większą liczbą sygnałów to {n_ew_3plus}, a liczba spółek bez żadnego sygnału: {n_ew_zero}.
- Od początku roku prowadzi {ytd_top_name} ({ytd_top}). Na plusie jest {n_ytd_positive} z {n_companies} spółek, a fundusz Beta ETF WIG20TR, który przybliża całkowitą stopę zwrotu z indeksu, zyskał {etf_ytd}.

[[figure:exec_roe_trend]] Mediana ROE spółek niefinansowych i finansowych według roku obrotowego

Mediana spółek niefinansowych zaczynała okres w okolicach {roe_med_first}, szczyt {roe_med_peak} osiągnęła w {roe_med_peak_year} roku, a w {roe_med_low_year} roku, czyli w roku pandemii, spadła do {roe_med_low}. Między 2021 a 2023 rokiem wróciła na poziom tuż poniżej dawnego szczytu, w {fy_prev} roku obniżyła się do {roe_med_prev}, a w {fy} wynosi {roe_med}. Skoro mediana potrafi tak mocno się wahać w ciągu dekady, zyski spółek niefinansowych wyraźnie podążają za koniunkturą.

Instytucje finansowe poszły inną drogą. Z wyjątkiem spadku w 2020 roku ich mediana trzymała się blisko {fin_roe_med_first} aż do 2022 roku, a potem wzrosła do {fin_roe_med} w {fy}. W {fy_prev} i {fy} roku typowa instytucja finansowa zarabiała na kapitale więcej niż typowa spółka niefinansowa, czego we wcześniejszych latach szeregu nie było.

> Rentowność jest dobra w medianie, a pod spodem nierówna. W {n_roic_above_wacc} z {n_roic_spread} spółek ROIC przewyższa koszt kapitału, natomiast kilka kapitałochłonnych grup energetycznych i surowcowych go nie zarabia, a {spread_bottom_name} ma spread {spread_bottom} względem WACC.

[[pagebreak]]

# Rynek: dziesięć lat i bieżący rok

WIG20 skupia {n_companies} największych i najpłynniejszych spółek warszawskiej giełdy. Wagi pochodzą z migawki indeksu według stanu na {weights_date}, a stopy zwrotu są całkowite, czyli uwzględniają dywidendy.

[[figure:market_weights]] Wagi spółek w indeksie, z podziałem na spółki niefinansowe i finansowe

Wykres ustawia spółki według wagi i barwi je zgodnie z podziałem, który przewija się przez cały raport: niefinansowe w kolorze indygo, finansowe w grafitowym. Największą wagę ma {weight_top_name} ({weight_top}), a trzy największe wagi razem dają {weight_top3} indeksu. Instytucje finansowe stanowią łącznie {weight_financials}.

Dla oceny kondycji finansowej ta koncentracja ma znaczenie. O zachowaniu indeksu decyduje kilka nazw i sektor bankowy, więc jego wynik słabo opisuje typową spółkę.

[[figure:market_ytd]] Całkowita stopa zwrotu od początku roku według spółek na tle Beta ETF WIG20TR

~ Stopa całkowita uwzględnia dywidendy. Linia przerywana to Beta ETF WIG20TR (ETFBW20TR), który służy tu jako przybliżenie całkowitej stopy zwrotu z indeksu.

Beta ETF WIG20TR zyskał od początku roku {etf_ytd}. Na plusie jest {n_ytd_positive} z {n_companies} spółek, najlepiej wypada {ytd_top_name} ({ytd_top}), a najgorzej {ytd_bottom_name} ({ytd_bottom}). Mediana spółek to {ytd_median}, czyli mniej niż przybliżenie indeksu, co sugeruje, że spółki o większych wagach radziły sobie lepiej niż typowa.

Czerwone słupki oznaczają spółki z ujemną stopą zwrotu. Ranking od początku roku niewiele mówi o jakości biznesu, bo mierzy zmianę oczekiwań w ciągu kilku miesięcy. Dlatego w kolejnych rozdziałach kondycję oceniamy na podstawie sprawozdań, a dane rynkowe traktujemy jako tło.

[[figure:market_cagr]] Średnioroczna całkowita stopa zwrotu od 2016 roku lub od debiutu

Spojrzenie na dziesięć lat zmienia kolejność. Prowadzą Benefit Systems, CD Projekt i Dino Polska, ze stopami zwrotu wyraźnie powyżej słupka Beta ETF. ORLEN i Tauron znajdują się tuż nad nim, podobnie jak większość banków. Poniżej słupka ETF jest {n_cagr_below_etf} spółek: PGE, Pepco Group, Modivo i Allegro wyraźnie, a Alior Bank i KRUK minimalnie. Sam słupek ETF liczymy dopiero od {etf_start_year} roku, od którego dostępne są jego notowania, więc obejmuje krótszy okres niż słupki za pełne dziesięć lat.

Jaśniejsze słupki oznaczają spółki notowane dopiero po 2016 roku, więc ich wynik liczymy od debiutu. Dino Polska zadebiutowała w 2017 roku, Allegro w 2020, a Pepco Group w 2021. Ich okres jest krótszy, a w przypadku dwóch ostatnich debiutów także bardziej wyboisty, dlatego nie należy ich porównywać jeden do jednego ze słupkami za cały okres.

[[table:market_table]] Dwadzieścia spółek indeksu: ścieżka analizy, waga, stopa zwrotu od początku roku i za ostatni rok

Ponieważ dane sięgają {data_through}, okno roczne i okno od początku roku pokrywają się prawie w całości, więc obie kolumny różnią się głównie tam, gdzie kurs mocno się zmienił na przełomie roku. Spółka, która wyróżnia się w obu kolumnach, przeszła trwałą zmianę, a to mocniejszy sygnał niż pojedyncze okno.

Wszystkie liczby dotyczą dzisiejszych członków indeksu. Brakuje spółek, które w ciągu dekady z indeksu wypadły, co zwykle poprawia średnie dziesięcioletnie, a spółki, które dołączyły później, wchodzą od debiutu. Dziesięcioletnie mediany i stopy zwrotu opisują więc spółki, które przetrwały, a nie całą historię indeksu.

> Indeks jest skoncentrowany: trzy największe wagi dają razem {weight_top3}, a instytucje finansowe stanowią {weight_financials}. To, co robi WIG20, mówi tyle samo o kilku nazwach i sektorze bankowym, co o typowej spółce.

[[pagebreak]]

# Spółki niefinansowe

Spółki niefinansowe (liczba: {n_corporates}) to członkowie indeksu spoza sektora finansowego: energetyka, górnictwo, budownictwo, handel, e-commerce i gry. Czytamy je przez EBITDA, zadłużenie, płynność i przepływy pieniężne, w wariancie raportowanym, a tam, gdzie to istotne, także po korekcie o leasing.

## Macierz kondycji

Mapa cieplna zestawia osiem miar za rok obrotowy {fy}: ROE, marżę EBITDA, spread ROIC minus WACC, dług netto / EBITDA, pokrycie odsetek, płynność bieżącą, relację wolnych przepływów do EBITDA oraz wskaźnik Altmana Z''. Kolor oznacza pozycję w grupie, a nie odległość od progu. Czerwona komórka znaczy więc, że spółka wypada słabiej niż pozostałe, i sama w sobie nie świadczy o zagrożeniu.

[[figure:health_matrix]] Macierz kondycji za ostatni rok obrotowy: osiem miar uszeregowanych w grupie porównawczej

~ n/m oznacza ROE niemiarodajne, kreska wartość, której nie da się policzyć, a gotówka netto ujemny dług netto. Benefit Systems i Modivo nie mają danych za ten rok.

Żadna spółka nie jest mocna we wszystkim i żadna nie jest słaba we wszystkim. Najrówniejszy profil ma Grupa Kęty: jej jedyna wyraźnie słabsza komórka to dług netto / EBITDA, a sama wartość wskaźnika jest umiarkowana. CD Projekt prowadzi pod względem marży, płynności i wskaźnika Z'', choć jego wolne przepływy są ujemne, ponieważ nakłady inwestycyjne obejmują zaktywowane koszty produkcji gier.

Na dole macierzy są PGE i Pepco Group. PGE zajmuje ostatnie miejsce pod względem ROE, spreadu ROIC minus WACC i pokrycia odsetek, a we wskaźniku Z'' jest blisko dna, natomiast Pepco Group łączy ROE n/m ze słabą płynnością bieżącą i najniższym wskaźnikiem Z''. Niektóre komórki są puste z przyczyn strukturalnych. Budimex nie ma ROIC, bo jego gotówka netto przewyższa kapitał własny, a Pepco Group nie ma w tym roku danych o długu netto.

[[table:corp_table]] Kluczowe wskaźniki spółek niefinansowych za ostatni rok obrotowy

Typowa spółka osiąga ROE {roe_med} i marżę EBITDA {ebitda_margin_med}. Mediana długu netto / EBITDA to {net_debt_to_ebitda_med}, a po wyłączeniu leasingu {net_debt_to_ebitda_med_la}; mediana pokrycia odsetek wynosi {interest_cover_med}.

Zadłużenie jest w całej grupie niskie. Liczba spółek z gotówką netto: {n_net_cash}. Najwięcej długu w relacji do EBITDA ma {nd_ebitda_top_name} ({nd_ebitda_top}), a liczba spółek powyżej trzykrotności: {n_nd_ebitda_above_3}. Słabszą stroną jest płynność: mediana wskaźnika bieżącej płynności to {current_ratio_med}, ledwie powyżej jedności. Handel działa z założenia na kredycie kupieckim, więc ten wskaźnik trzeba czytać razem z przepływami pieniężnymi.

W kolumnie Altmana Z'' w strefie bezpiecznej jest {z_safe} spółek, w szarej {z_grey}, a w strefie zagrożenia {z_distress}. Liczba spółek bez oceny wynosi {z_na}, bo w sprawozdaniu nie oznaczono pozycji, której model potrzebuje, na przykład zysków zatrzymanych.

## Rentowność w dziesięciu latach

[[figure:corp_roe_sm]] ROE poszczególnych spółek niefinansowych na tle mediany grupy

~ Linia przerywana to mediana spółek niefinansowych w danym roku obrotowym. Linie urywają się tam, gdzie ROE oznaczono jako n/m albo brakuje sprawozdania.

Małe wykresy pokazują, jak stabilne są zyski poszczególnych spółek. Budimex, Grupa Kęty i Dino Polska utrzymują się powyżej mediany przez większość dekady, a po 2020 roku dołączył do nich LPP. ROE Dino Polska spada co roku od 2022 i jest dziś blisko mediany.

PGE i Tauron przez większość okresu pozostają poniżej mediany. PGE jest pod medianą w każdym roku, a jej ROE jest ujemne w {fy_prev} i {fy} roku. Tauron miał stratę w 2020 roku, a w {fy} niemal dogonił medianę.

Spółki o największych wahaniach podążają za swoimi branżami. ORLEN miał szczyt w 2022 roku, a w ostatnich dwóch latach zarabia na kapitale niewiele, co jest typową ścieżką producenta paliw po roku wyjątkowo wysokich marż. KGHM osiągnął szczyt w 2021 roku, a w 2023 odnotował stratę, co pasuje do firmy metalowej, wystawionej na ceny surowców i odpisy aktualizujące. Skok CD Projekt w 2020 roku i szybki powrót do mediany są typowe dla producenta gier, którego wyniki zależą od dat premier. Allegro poniosło stratę w 2022 roku i od tamtej pory poprawia wynik rok po roku. To wyjaśnienia branżowe, a raport nie rozkłada tych wyników na składniki.

Niektóre linie są krótkie. Dane Modivo przerywają lata n/m i kończą się po 2022 roku, ROE Pepco Group jest n/m w ostatnich dwóch latach, a Allegro i Pepco Group weszły na giełdę w 2020 i 2021 roku. Mediana w danym roku opiera się więc na grupie o zmiennej wielkości.

## MSSF 16 i leasing

Od 2019 roku MSSF 16 wprowadza do bilansu niemal każdy leasing. Czynsz znika z kosztów operacyjnych, więc rośnie EBITDA, a zobowiązanie leasingowe zwiększa dług. Sieć handlowa z dużą liczbą wynajmowanych sklepów wygląda dzisiaj na bardziej rentowną i bardziej zadłużoną niż w czasach MSR 17.

Aby porównywać spółki, każdą miarę liczymy w dwóch wariantach. Wariant raportowany bierze sprawozdania takimi, jakie są. Wariant po korekcie o leasing, czyli bez MSSF 16, traktuje opłaty leasingowe jako koszt operacyjny, a zobowiązania leasingowe jako zobowiązania niebędące długiem, tak jak działalność wyglądała według MSR 17. Noty rzadko wyodrębniają amortyzację aktywów z tytułu prawa do użytkowania i odsetki leasingowe, więc korekta opiera się na dwóch przybliżeniach: gotówkowej spłacie zobowiązań leasingowych oraz zobowiązaniach leasingowych pomnożonych przez koszt długu.

[[figure:ifrs16]] Dług netto / EBITDA: wariant raportowany i po korekcie o leasing

Zdecydowanie największą różnicę widać u spółki {ifrs16_gap_name}: z {ifrs16_gap_rep} do {ifrs16_gap_la}. W LPP większość raportowanego długu netto to zobowiązania leasingowe związane z siecią sklepów, a po ich wyłączeniu wskaźnik spada z drugiego najwyższego wśród spółek niefinansowych do środka stawki. ORLEN przechodzi z umiarkowanego długu netto do poziomu zbliżonego do zera, a gotówka netto Budimeksu rośnie. Tauron i Allegro przesuwają się nieznacznie. Grupa Kęty, KGHM, Dino Polska i CD Projekt prawie się nie zmieniają, bo leasing jest u nich niewielki w stosunku do zysków.

PGE widać tylko w wersji raportowanej, ponieważ w jego rachunku przepływów pieniężnych spłata kredytów i leasingów jest ujęta w jednej pozycji. Pepco Group nie ma na wykresie, bo w sprawozdaniu brakuje długu netto za ten rok.

[[table:ifrs16_table]] Korekta o leasing: marża EBITDA, dług netto / EBITDA i ROIC, wariant raportowany i po korekcie

Mediana marży EBITDA spada z {ebitda_margin_med} do {ebitda_margin_med_la}, a mediana długu netto / EBITDA z {net_debt_to_ebitda_med} do {net_debt_to_ebitda_med_la}. Oba wskaźniki maleją, bo korekta odejmuje koszt leasingu od EBITDA i zobowiązania leasingowe od długu, przy czym dług spada bardziej niż zyski. Mediana pokrycia odsetek rośnie z {interest_cover_med} do {interest_cover_med_la}, ponieważ odsetki leasingowe znikają z kosztów finansowych.

Mediana ROIC prawie się nie zmienia: {roic_med} w wariancie raportowanym wobec {roic_med_la} po korekcie. Zysk operacyjny i kapitał zainwestowany kurczą się razem, więc stopa zwrotu z kapitału faktycznie zaangażowanego w biznes pozostaje podobna. Kolumna z podstawą korekty pokazuje, jak zbudowano każdy wiersz po korekcie, a większość opiera się na przybliżeniu z rachunku przepływów, więc to oszacowania, a nie dane z jednolitych znaczników. Do porównania najemcy ze spółką, która jest właścicielem aktywów, lepszy jest widok po korekcie. W testach kowenantów decyduje definicja z umowy kredytowej.

## Analiza DuPonta pięcioczynnikowa

Rozkład DuPonta dzieli ROE na pięć czynników: obciążenie podatkowe (zysk netto do zysku przed opodatkowaniem), obciążenie odsetkowe (zysk przed opodatkowaniem do EBIT), marżę EBIT, rotację aktywów i mnożnik kapitałowy. Po pomnożeniu dają dokładnie ROE. Liczymy je na łącznym zysku netto i łącznym kapitale własnym, więc wynik odbiega nieco od ROE z nagłówków, które uwzględnia tylko zysk i kapitał przypadające akcjonariuszom jednostki dominującej.

[[figure:dupont]] Rotacja aktywów a marża EBIT; wielkość bąbla to mnożnik kapitałowy

Wykres pokazuje trzy różne sposoby na zarabianie. CD Projekt ma zdecydowanie najwyższą marżę, najniższą rotację aktywów i prawie żadnej dźwigni. Dino Polska znajduje się na przeciwnym biegunie: cienka marża, ale aktywa rotują szybciej niż gdziekolwiek indziej w grupie. Większość pozostałych spółek mieści się w pasie umiarkowanych marż i umiarkowanej rotacji.

Wielkość bąbla dodaje trzeci wymiar. Największy bąbel ma Pepco Group, którego mnożnik kapitałowy daleko przekracza resztę grupy, i właśnie dlatego jego ROE oznaczono jako n/m. PGE leży poniżej linii zera, bo jego marża EBIT jest ujemna.

[[table:dupont_table]] Pięcioczynnikowy rozkład DuPonta ROE według spółek

~ Ostatni wiersz to mediana spółek ujętych w tabeli.

Budimex pokazuje, jak wysokie ROE można zbudować na dźwigni: jego marża EBIT jest poniżej mediany grupy, a zwrot podnosi wysoki mnożnik kapitałowy. To częste wśród wykonawców, którzy część działalności finansują zaliczkami od klientów i zobowiązaniami wobec dostawców, ale oznacza też, że wynik zależy od cienkiej podstawy kapitałowej. Grupa Kęty osiąga wysokie ROE przy mnożniku bliskim medianie, marży powyżej mediany i szybko rotujących aktywach, więc ma mocniejszą konstrukcję.

ORLEN łączy cienką marżę EBIT z obciążeniem podatkowym znacznie niższym niż u pozostałych spółek, więc duża część jego zysku przed opodatkowaniem trafia do podatku. Dino Polska zarabia na wolumenie. Zwrot zbudowany na marży i rotacji można powtarzać z roku na rok, a zwrot oparty na dźwigni jest bardziej wystawiony na ryzyko, gdy zyski spadają.

## ROIC a WACC

Zwrot z kapitału zainwestowanego (ROIC) to zysk operacyjny po opodatkowaniu podzielony przez kapitał własny powiększony o dług netto. WACC to koszt tego kapitału. Spółka tworzy wartość, gdy ROIC przewyższa WACC, a różnica między nimi to spread, który tu analizujemy.

[[figure:roic_wacc]] Spread ROIC minus WACC według spółek, w punktach procentowych

W {n_roic_above_wacc} z {n_roic_spread} spółek, dla których da się policzyć spread, ROIC przewyższa koszt kapitału. Najwyższy dodatni spread ma {spread_top_name} ({spread_top}), a najniższy ujemny {spread_bottom_name} ({spread_bottom}). Mediana spreadu wynosi {roic_minus_wacc_med}, przy medianie ROIC {roic_med} i medianie WACC {wacc_med}.

Pod kreską znajdują się KGHM, ORLEN i PGE, czyli kapitałochłonne grupy energetyczne lub surowcowe, w których ogromna baza aktywów rozwadnia zwroty. Tauron, także grupa energetyczna, zarabia na swój koszt kapitału. Budimex i Pepco Group nie mają spreadu. Gotówka netto Budimeksu przewyższa jego kapitał własny, co daje ujemny kapitał zainwestowany, a Pepco Group nie ma w tym roku danych o długu netto.

[[table:wacc_table]] Założenia kosztu kapitału, WACC i ROIC spółek niefinansowych

~ Koszt kapitału własnego = stopa wolna od ryzyka + beta × premia za ryzyko. WACC waży kapitał własny i dług netto według wartości księgowych.

Wszystkie spółki mają tę samą stopę wolną od ryzyka ({rf}), premię za ryzyko ({erp}) i koszt długu przed opodatkowaniem ({cost_of_debt}). Różnice w WACC wynikają więc z bety, która mieści się między {beta_min} a {beta_max}, oraz z udziału kapitału własnego. LPP dobrze pokazuje wagę tego drugiego czynnika: ma najwyższą betę, a jego WACC jest poniżej mediany, ponieważ w wariancie raportowanym zobowiązania leasingowe wchodzą do długu netto i obniżają udział kapitału własnego.

W wariancie po korekcie o leasing mediana WACC rośnie do {wacc_med_la}, bo zobowiązania leasingowe wychodzą z wagi długu, a mediana spreadu wynosi {roic_minus_wacc_med_la} wobec {roic_minus_wacc_med} w wariancie raportowanym. Wagi księgowe i jedna bieżąca beta to uproszczenia, więc spready najlepiej czytać jako ranking, a nie jako dokładne wartości.

## Wolne przepływy pieniężne

Wolne przepływy pieniężne (FCF) to tu przepływy z działalności operacyjnej pomniejszone o nakłady inwestycyjne, pokazane jako odsetek EBITDA. Wskaźnik mówi, ile zysku operacyjnego zostaje po tym, jak firma zapłaciła za utrzymanie i rozwój swojej działalności.

[[figure:fcf]] Wolne przepływy pieniężne jako odsetek EBITDA

Mediana konwersji wynosi {fcf_conversion_med}, a po odjęciu opłat leasingowych {fcf_conversion_med_la}. Spółki z dostępnymi danymi wypracowały razem {fcf_total_bn} mld zł wolnych przepływów, z czego {fcf_top_share} przypada na samą spółkę {fcf_top_name}. Liczba spółek z ujemnymi wolnymi przepływami: {n_fcf_negative}. To KGHM, którego nakłady inwestycyjne przekroczyły w tym roku przepływy operacyjne, oraz CD Projekt, którego nakłady obejmują zaktywowane koszty produkcji gier.

Pepco Group i ORLEN zamieniają w wolne przepływy większość EBITDA, a Tauron i PGE niewiele, co jest typowe dla spółek energetycznych, które dużo inwestują w sieci i wytwarzanie. Jeden rok to słaby przewodnik, bo wydatki inwestycyjne są nierówne, a kapitał obrotowy się waha. Bardzo wysoka konwersja bywa równie dobrze kwestią terminu płatności i nakładów, co jakości zysków.

> Większość spółek niefinansowych jest w dobrej kondycji: ma niskie zadłużenie, dodatnie przepływy pieniężne i zwrot wyższy niż koszt kapitału. Wyjątki skupiają się w kapitałochłonnych grupach energetycznych i surowcowych oraz w Pepco Group, którego bilans zostawia bardzo mało kapitału własnego.

[[pagebreak]]

# Instytucje finansowe

Wśród członków indeksu instytucje finansowe (liczba: {n_financials}) to banki (liczba: {n_banks}), PZU (ubezpieczenia) i KRUK (windykacja). Bank nie ma EBITDA w zwykłym sensie, a dźwignia jest jego modelem biznesowym: depozyty to jego dług, a kredyty to jego aktywa operacyjne. Dług netto / EBITDA i wskaźnik bieżącej płynności wprowadzałyby w błąd, dlatego ten rozdział korzysta z ROE, marży odsetkowej netto, wskaźnika koszty/dochody, kosztu ryzyka, relacji kredytów do depozytów i kapitału regulacyjnego (Tier 1).

## Banki

[[figure:fin_roe_sm]] ROE poszczególnych instytucji finansowych na tle mediany grupy

~ Linia przerywana to mediana instytucji finansowych w danym roku obrotowym. Linie urywają się tam, gdzie brakuje danych za rok.

Do 2022 roku mediana instytucji finansowych zarabiała na kapitale w okolicach {fin_roe_med_first}, z wyjątkiem spadku w 2020. Od 2023 roku zwroty rosły w bankach, a w {fy} pięć banków mieści się w wąskim paśmie: najwyższe ROE ma {bank_roe_top_name} ({bank_roe_top}), a najniższe {bank_roe_bottom_name} ({bank_roe_bottom}).

Lata pośrednie były bardziej rozproszone. Alior Bank i PKO Bank Polski miały ujemne ROE w 2020 roku (w PKO to strata po przekształceniu danych), a mBank w 2021 i 2022. W tym okresie na kilka polskich banków wpływały rezerwy na ryzyko prawne związane z walutowymi kredytami hipotecznymi, a pandemia podniosła koszty ryzyka wszędzie, ale sprawozdania użyte w tym zbiorze danych nie rozkładają wyniku na składniki. PZU w większości lat utrzymywał się powyżej mediany, a KRUK mocno odbił po spadku w 2020 roku.

Niektóre szeregi są niepełne. Alior Bank nie ma danych sprzed 2019 roku ani za 2023, a Bank Pekao nie ma punktu ROE za 2023 rok.

[[figure:fin_nim_ci]] Marża odsetkowa netto a wskaźnik koszty/dochody banków; wielkość bąbla to ROE

~ Wskaźnik koszty/dochody liczymy względem dochodów podstawowych, czyli wyniku odsetkowego i prowizyjnego netto, więc nie musi się zgadzać z wartościami publikowanymi przez same banki.

Banki dochodzą do podobnych zwrotów różnymi drogami. Alior Bank ma najwyższą marżę odsetkową netto przy kosztach powyżej mediany. Bank Pekao ma najwyższy wskaźnik koszty/dochody, a Erste Bank Polska najniższy, natomiast mBank ma najcieńszą marżę, ale koszty trzyma niemal najlepiej w grupie. Bąble mają prawie ten sam rozmiar, więc ROE mieści się w wąskim paśmie, choć proporcje marży i kosztów są różne.

[[table:bank_table]] Banki: ROE, marża odsetkowa netto, koszty/dochody, koszt ryzyka, kredyty do depozytów i Tier 1

Typowy bank osiąga ROE {bank_roe_med} przy marży odsetkowej netto {bank_nim_med} i wskaźniku koszty/dochody {bank_ci_med}. Koszt ryzyka, czyli odpisy kredytowe w relacji do portfela, wynosi w medianie {bank_cor_med} i jest niski.

Depozyty w pełni finansują kredyty: mediana relacji kredytów do depozytów to {bank_ltd_med}, a żaden bank nie pożycza więcej, niż przyjmuje. Mediana współczynnika Tier 1 wynosi {bank_tier1_med}. Kapitał wygląda komfortowo, choć raport nie zestawia go z indywidualnym wymogiem każdego banku. Słabym punktem jest marża, która zależy od cyklu stóp opisanego w rozdziale makroekonomicznym.

## Ubezpieczenia i windykacja

[[table:nonbank_table]] PZU i KRUK: zwrot, wyniki ubezpieczeniowe i miary zadłużenia

PZU osiąga ROE {pzu_roe}. Wskaźnik mieszany (combined ratio) {pzu_combined} jest poniżej stu procent, więc działalność ubezpieczeniowa jest zyskowna jeszcze przed przychodami z inwestycji, a wskaźnik Solvency II ({pzu_solvency}) daleko przekracza wymóg regulacyjny. U ubezpieczyciela te dwie miary mówią o kondycji więcej niż jakikolwiek wskaźnik zadłużenia. PZU w większości lat był powyżej mediany instytucji finansowych, a w ostatnich dwóch latach ta różnica się zamknęła.

KRUK ma ROE {kru_roe}, czyli więcej niż najlepszy bank ({bank_roe_top}). Jego zadłużenie, mierzone długiem netto do gotówkowej EBITDA, wynosi {kru_nd_cash_ebitda} i wyraźnie przekracza medianę spółek niefinansowych ({net_debt_to_ebitda_med}). Firma kupująca portfele wierzytelności finansuje zakupy obligacjami i kredytami bankowymi, więc wyższa dźwignia wynika z modelu biznesowego, a gotówkowa EBITDA odzwierciedla wpływy z windykacji, z których ten dług jest obsługiwany. Dane KRUK zaczynają się w 2018 roku, ponieważ nie udało się pozyskać sprawozdań za 2016 i 2017.

> Instytucje finansowe zarabiają w medianie {fin_roe_med} na kapitale, dzięki wysokim marżom i niskim odpisom kredytowym. Te same marże są tym, czemu zagraża cykl obniżek stóp.

[[pagebreak]]

# Radar wczesnego ostrzegania

Radar zamienia wskaźniki spółek niefinansowych na siedem sygnałów typu tak lub nie dla każdej spółki za rok obrotowy {fy}. Są to: wskaźnik Altmana Z'' w strefie zagrożenia, dług netto / EBITDA powyżej trzykrotności, pokrycie odsetek poniżej trzykrotności, wskaźnik bieżącej płynności poniżej jedności, ujemne wolne przepływy pieniężne, ujemne lub n/m ROE oraz ROIC poniżej WACC. Brak danych nigdy nie uruchamia sygnału. Liczba sygnałów to filtr pokazujący, na co patrzeć w pierwszej kolejności, a nie rating.

[[figure:altman_zones]] Spółki niefinansowe według strefy Altmana Z'' w poszczególnych latach obrotowych

Wskaźnik Altmana Z'' łączy kapitał obrotowy, zyski zatrzymane, zysk operacyjny i relację kapitału własnego do zobowiązań w jedną liczbę z trzema strefami: bezpieczną powyżej {altman_safe}, zagrożenia poniżej {altman_distress} i szarą pomiędzy nimi. Grupa w strefie bezpiecznej była najliczniejsza w pierwszych dwóch latach szeregu, a potem się skurczyła, ustępując miejsca strefie szarej. Strefa zagrożenia miała szczyt w 2019 i 2020 roku, w 2023 roku była pusta, a w {fy_prev} i {fy} roku znów się zaludniła.

W {fy} roku wygląda to tak: strefa bezpieczna {z_safe}, szara {z_grey}, zagrożenia {z_distress}, bez oceny {z_na}. Wzrost liczby spółek w strefie zagrożenia w 2019 roku może po części odzwierciedlać MSSF 16, który powiększył bilanse i zobowiązania, a model nigdy nie był na to kalibrowany. Zmienia się też próba: Allegro wchodzi w 2020 roku, Pepco Group w 2021, a jasne słupki oznaczają spółki, których nie da się ocenić.

[[table:ew_table]] Sygnały wczesnego ostrzegania według spółek niefinansowych

~ Sygnały liczymy w wariancie raportowanym. Puste pole oznacza, że miary nie da się policzyć, a puste pole nigdy nie liczy się jako sygnał.

Najwięcej sygnałów uruchamia {ew_max_name}: {ew_max} z siedmiu. Chodzi o strefę zagrożenia, pokrycie odsetek, płynność, ROE i ROIC poniżej WACC. Bez sygnału zostają tylko zadłużenie i przepływy pieniężne. Nawet ten wskaźnik zadłużenia wygląda korzystniej, niż jest, bo EBITDA PGE zawiera odpisy aktualizacyjne dodane z powrotem, a zysk operacyjny i ROIC ich nie pomijają.

Kolejny jest Pepco Group: uruchamia sygnały strefy zagrożenia, pokrycia odsetek poniżej trzykrotności, wskaźnika bieżącej płynności poniżej jedności i ROE n/m. Jego wolne przepływy są mocne, a zadłużenia i spreadu nie da się ocenić bez długu netto. Liczba spółek z trzema lub większą liczbą sygnałów to {n_ew_3plus}, a liczba spółek bez żadnego sygnału: {n_ew_zero}.

Najczęstszy jest sygnał płynności: uruchamia go {n_ew_liquidity} z {n_corp_fy} spółek. Większość tych przypadków to sieci handlowe, które z założenia działają na kredycie kupieckim, więc sygnał odzwierciedla model biznesowy, a nie napięcie finansowe. Sygnał pokrycia odsetek pojawia się u {n_ew_cover} spółek i jest poważniejszy, bo oznacza, że zysk ledwo obsługuje dług. Liczba spółek z sygnałem zadłużenia: {n_nd_ebitda_above_3}, a z ujemnymi wolnymi przepływami: {n_fcf_negative}.

Model Altmana Z'' oszacowano przed laty na spółkach niefinansowych, głównie produkcyjnych, i jest on filtrem, a nie prognozą. Biznesy lekkie kapitałowo i bogate w gotówkę, takie jak CD Projekt, dostają bardzo wysokie oceny, a sieci handlowe z dużą liczbą leasingów mogą dostać niskie bez realnej bliskości niewypłacalności. Instytucje finansowe wyłączono, ponieważ dane wejściowe modelu nie pasują do ich bilansów.

> Liczba spółek z trzema lub większą liczbą sygnałów to {n_ew_3plus}, a najwięcej sygnałów ma {ew_max_name}. W pozostałych przypadkach sygnały są pojedyncze i odzwierciedlają głównie modele biznesowe, takie jak płynność w handlu czy nakłady na produkcję gier, a nie kłopoty finansowe.

[[pagebreak]]

# Tło makroekonomiczne

Stopy procentowe, inflacja i wzrost gospodarczy działają na obie części analizy. Ustalają koszt kapitału spółek niefinansowych i kształtują marże banków.

[[figure:macro_rates]] Stopa referencyjna NBP, rentowność polskich 10-letnich obligacji i inflacja HICP

NBP podnosił stopę referencyjną od końca 2021 roku do szczytu {nbp_rate_peak}, utrzymywał ją na tym poziomie, gdy inflacja HICP osiągnęła szczyt {hicp_peak} (odczyt za {hicp_peak_period}), i od tamtej pory ją obniża. Stopa wynosi dziś {nbp_rate} po decyzji z {nbp_rate_period}, a najnowszy odczyt inflacji w zbiorze danych to {hicp} za {hicp_period}.

Rentowność obligacji 10-letnich nie poszła w dół za stopą referencyjną. Wynosi {pl10y} (odczyt za {pl10y_period}), czyli dużo więcej niż stopa referencyjna {nbp_rate}. Przy wycenie liczy się długi koniec krzywej: stopa wolna od ryzyka w modelu za rok obrotowy {fy} to roczna średnia rentowność obligacji 10-letnich, {rf}. Przy dzisiejszym poziomie rentowności w następnej edycji wyszedłby wyższy koszt kapitału własnego, ceteris paribus, a to podnosi poprzeczkę dla ROIC.

W bankach to stopa referencyjna kształtuje marżę. Skok ROE banków po 2022 roku nastąpił po cyklu zacieśniania. Gdy stopa spada ze szczytu {nbp_rate_peak} w kierunku {nbp_rate}, rentowność aktywów zwykle dostosowuje się szybciej niż koszt depozytów, więc presja na marżę jest głównym ryzykiem dla wyników opisanych w rozdziale o instytucjach finansowych.

[[figure:macro_gdp]] Realny wzrost PKB rok do roku w ujęciu kwartalnym

PKB skurczył się w roku pandemii 2020, mocno odbił w 2021 i 2022 roku, a w pierwszej połowie 2023 roku spadł nieznacznie poniżej zera. Od 2024 roku wzrost jest stabilny, a ostatni odczyt to {gdp} za {gdp_period}. Dołek wzrostu zbiega się z dołkiem mediany ROE spółek niefinansowych w {roe_med_low_year} roku, a słabsze ROE w {fy_prev} roku przychodzi rok po spowolnieniu z 2023, choć związek między tymi zjawiskami wymagałby analizy na poziomie spółek.

Sektory reagują różnie. Banki zyskują na wyższych stopach, a spółki energetyczne są wystawione na regulację cen energii, która od szoku inflacyjnego w 2022 roku jest stałym czynnikiem. Raport nie kwantyfikuje tych efektów.

> Stopy łączą obie części raportu: rentowność obligacji 10-letnich wyznacza koszt kapitału własnego spółek niefinansowych, a stopa referencyjna NBP napędza marże banków.

[[pagebreak]]

# Metodyka i jakość danych

Każda miara występuje w dwóch wariantach: raportowanym, czyli takim, jak w sprawozdaniu, oraz po korekcie o leasing (bez MSSF 16). Mediany pomijają braki i wartości n/m, więc grupa, z której liczymy medianę, zmienia się wraz z debiutami i lukami w danych. Dane sięgają {data_through}, a liczby pochodzą z przetworzonych zbiorów danych, które sprawdzamy z przeliczonym skoroszytem Excel Master.

## Założenia kosztu kapitału

WACC opiera się na modelu wyceny aktywów kapitałowych (CAPM). Koszt kapitału własnego to stopa wolna od ryzyka plus beta razy premia za ryzyko. Stopą wolną od ryzyka jest roczna średnia rentowność polskich obligacji 10-letnich, która za rok obrotowy {fy} wynosi {rf}. Premia za ryzyko ({erp}) pochodzi z zestawień Damodarana dla Polski, które do premii dla rynku dojrzałego dodają premię za ryzyko kraju.

Betę szacujemy raz dla każdej spółki na tygodniowych stopach zwrotu z pięciu lat względem Beta ETF WIG20TR i stosujemy do każdego roku, a jej wartości mieszczą się między {beta_min} a {beta_max}. Koszt długu to stopa referencyjna NBP plus stała marża kredytowa, która jest założeniem autora, i w {fy} roku wynosi {cost_of_debt}. Opodatkowujemy go według stawki ustawowej, a wagi to wartości księgowe kapitału własnego i dodatniego długu netto.

[[table:assumptions_table]] Założenia kosztu kapitału

~ Beta ETF WIG20TR (ETFBW20TR) jest przybliżeniem portfela rynkowego przy szacowaniu bety, ponieważ darmowe źródło notowań nie przechowuje historii samego indeksu.

Uproszczenia przesuwają wynik w znanych kierunkach. Wagi księgowe zaniżają WACC spółek notowanych powyżej wartości księgowej, bo kapitał własny jest droższym źródłem, a jego waga wychodzi zbyt niska. Jedna bieżąca beta narzuca dzisiejszą ocenę ryzyka na lata wcześniejsze, a stała marża pomija różnice w jakości kredytowej. Z tych powodów spready są najbardziej użyteczne jako ranking.

## Definicje wskaźników

Wskaźniki spółek niefinansowych liczymy na stanach z końca roku; marżę odsetkową i koszt ryzyka banków na średniej ze stanu początkowego i końcowego. ROE to zysk przypadający właścicielom podzielony przez kapitał własny przypadający właścicielom. ROIC to EBIT opodatkowany według stawki ustawowej, podzielony przez kapitał własny plus dług netto; nie jest określony, gdy kapitał zainwestowany nie jest dodatni. Wolne przepływy pieniężne to przepływy operacyjne minus nakłady inwestycyjne, a pokrycie odsetek to EBIT do kosztów finansowych. Wskaźnik Altmana Z'' bierzemy w wersji dla firm nieprodukcyjnych i rynków wschodzących.

EBITDA to zysk operacyjny plus amortyzacja w ujęciu ze znaczników sprawozdań. Rok z dużymi odpisami aktualizacyjnymi może więc pokazać wysoki dług netto / EBITDA. Wyjątkiem jest PGE: w jego sprawozdaniach jest tylko pozycja amortyzacji, która zawiera odpisy, więc odpisy dodajemy z powrotem i EBITDA jest wyższa. Amortyzacja i nakłady CD Projekt obejmują projekty produkcji gier.

[[table:formulas_table]] Definicje wskaźników

Definicje podążają za sprawozdaniami, więc różnice w tym, jak spółki oznaczają swoje pozycje, widać jako różnice we wskaźnikach. Dlatego wiersze po korekcie o leasing mają znacznik podstawy, a luki zostają puste. Wskaźnik koszty/dochody banków liczymy względem dochodów podstawowych, czyli wyniku odsetkowego i prowizyjnego netto, bo to jedyna definicja dochodu, którą wszystkie banki oznaczają jednakowo.

ROE oznaczamy jako n/m, gdy kapitał własny jest poniżej dwudziestej części aktywów albo gdy ROE przekracza sto procent w którąkolwiek stronę. Liczba takich przypadków w {fy} roku to {nm_count}, a bieżący przypadek to {nm_name} z ROE {nm_roe}. Taka wartość wypada z median i jest pusta na wykresach.

## Pokrycie danych i ich jakość

[[figure:coverage]] Pokrycie danych według spółek i lat obrotowych

Zbiór zawiera {coverage_have} z {coverage_possible} możliwych obserwacji spółka-rok, czyli pokrycie wynosi {coverage_pct}; liczymy od debiutu giełdowego spółki lub od {first_fy} roku. Niektórzy emitenci nie publikują skonsolidowanego pakietu ESEF, który skrypt mógłby pobrać. W większości takich lat kluczowe pozycje wpisano ręcznie z raportu rocznego, z numerem strony przy każdej wartości, a czego nie udało się pozyskać, pozostaje puste.

Czerwone komórki to właśnie te luki: Alior Bank w latach 2016 do 2018 i w 2023, KRUK w 2016 i 2017, Benefit Systems w 2024 i 2025, Modivo w latach 2023 do 2025 oraz PGE w 2023. Jasne komórki oznaczają lata sprzed debiutu, jak w przypadku Allegro i Pepco Group. Mediany za dotknięte lata opierają się na mniejszej liczbie spółek, a trendy w pojedynczych spółkach trzeba czytać z tymi dziurami na uwadze.

[[table:dq_table]] Kontrole jakości danych według poziomu ważności

Liczba kontroli zakończonych błędem to {dq_error}, więc żadna kontrola nie zablokowała żadnej liczby z tego raportu. Ostrzeżeń jest łącznie {dq_warning}. Z tego {dq_missing} dotyczy brakujących danych podstawowych, czyli luk i niepełnych lat opisanych wyżej, a {dq_ltm_incomplete} niekompletnych danych za ostatnie dwanaście miesięcy, gdy w raportach śródrocznych brakuje pozycji potrzebnej do obliczeń.

Uwagi informacyjne ({dq_info}) dotyczą miksu źródeł danych i uzgodnień podatkowych i nie wymagają działania.

## Znane ograniczenia

- Błąd przeżywalności. Analiza dotyczy dzisiejszych członków indeksu, więc widok dziesięcioletni pomija spółki, które z indeksu wypadły, a spółki notowane później zaczynają od debiutu.
- Przybliżenie indeksu. Całkowitą stopę zwrotu z indeksu przybliża Beta ETF WIG20TR, którego wynik różni się od indeksu o opłaty i błąd odwzorowania.
- WACC. Wagi są księgowe, a do każdego roku stosujemy jedną bieżącą 5-letnią betę. Spready najlepiej czytać jako ranking.
- Korekta o leasing. Opiera się na dwóch przybliżeniach, czyli gotówkowej spłacie zobowiązań leasingowych oraz zobowiązaniach leasingowych razy koszt długu, ponieważ noty ESEF rzadko wyodrębniają amortyzację aktywów z tytułu prawa do użytkowania i odsetki leasingowe. W wierszach PGE po korekcie za 2024 i 2025 rok brakuje EBITDA i wszystkich wskaźników na niej opartych, bo w rachunku przepływów spółki spłata kredytów i leasingów jest w jednej pozycji.
- Częściowo wypełnione wiersze po korekcie. Gdy sprawozdanie nie wyodrębnia aktywów z tytułu prawa do użytkowania, jak u Allegro, Budimeksu, CD Projekt i KGHM w kilku latach, ROA, rotacja aktywów i Altman Z'' zostają puste. Gdy kredyty i leasingi leżą w jednej pozycji bilansu, jak u Budimeksu, KGHM, PGE i Tauronu w kilku latach, puste są też dług netto, zadłużenie i ROIC po korekcie.
- EBITDA. To zysk operacyjny plus wykazana amortyzacja, więc lata z dużymi odpisami mogą zawyżać zadłużenie. PGE dodaje odpisy z powrotem, a amortyzacja i nakłady CD Projekt obejmują projekty produkcyjne.
- Definicje ROE. ROE liczymy na zysku i kapitale przypadających właścicielom, natomiast ROE z rozkładu DuPonta na łącznym zysku netto i łącznym kapitale, żeby czynniki mnożyły się dokładnie.
- Lata wpisane ręcznie. Luki zostają dla Alior Banku, Benefit Systems, Modivo, PGE i KRUK, jak pokazuje mapa pokrycia, oraz dla części wyników Banku Pekao za 2022 i 2023 rok i zysku netto Alior Banku za 2022.
- LPP zmienił rok obrotowy w 2019 roku, więc jego dane za 2019 obejmują trzynaście miesięcy, od stycznia 2019 do stycznia 2020, a rok 2020 jest wypełniony tylko częściowo.

[[pagebreak]]

# Aneks: wskaźniki po korekcie o leasing

Tabela powtarza wskaźniki spółek niefinansowych za ostatni rok obrotowy w wariancie po korekcie o leasing (bez MSSF 16). Należy ją czytać obok danych raportowanych z rozdziału o spółkach niefinansowych. Pusta komórka oznacza, że w sprawozdaniu brakuje pozycji potrzebnej do korekty albo że wskaźnik nie jest określony.

[[table:appendix_la_table]] Wskaźniki spółek niefinansowych po korekcie o leasing za ostatni rok obrotowy

Mediany po korekcie o leasing to: marża EBITDA {ebitda_margin_med_la}, dług netto / EBITDA {net_debt_to_ebitda_med_la}, pokrycie odsetek {interest_cover_med_la}, wskaźnik bieżącej płynności {current_ratio_med_la}, ROIC {roic_med_la} i WACC {wacc_med_la}. Mediana wskaźnika Altmana Z'' wynosi {altman_z2_med_la} wobec {altman_z2_med} w wariancie raportowanym i opiera się na mniejszej liczbie spółek, bo kilka sprawozdań nie wyodrębnia aktywów z tytułu prawa do użytkowania.

Najemcy wyglądają jednocześnie na mniej rentownych i mniej zadłużonych, więc przy porównaniu ze spółkami, które są właścicielami aktywów, uczciwszy jest widok po korekcie. Główne wnioski raportu utrzymują się w obu wariantach: mediana spreadu względem kosztu kapitału pozostaje dodatnia, a KGHM i ORLEN nadal zarabiają mniej, niż kosztuje ich kapitał.
