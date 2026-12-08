# Integracje do wdrożenia

## Stan magazynowy: osobny workflow tylko do odczytu
Jeśli źródłem jest Apilo, zacznij od jednego SKU i porównania z panelem
fulfillment. Zweryfikuj, czy API pokazuje faktyczną liczbę opakowań dostępnych
do sprzedaży, a nie stan fizyczny razem z rezerwacjami albo sumę magazynów.
Zapisuj SKU, jednostkę, identyfikator magazynu i czas odczytu.
Brak danych albo błąd API nie oznacza zera. Integracja nie jest jeszcze podłączona.
