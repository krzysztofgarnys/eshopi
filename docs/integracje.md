# Integracje do wdrożenia

## Poczta: osobny, ręczny test IMAP
`workflows/02-imap-template.json` startuje nieaktywny i nie zawiera danych logowania.
Testuj na osobnej skrzynce lub folderze testowym. W n8n przypisz własne
poświadczenia IMAP. Wyślij fikcyjną wiadomość o temacie
`DEMO-MAIL-STOCK-MONITOR`, nie publikuj workflow i nie podpinaj go jeszcze do analizatora.

Przed włączeniem prawdziwej poczty: trwały klucz (konto, folder,
UIDVALIDITY, UID), zapisywanie wiadomości do trwałej kolejki przed
zatwierdzeniem postępu i ponowienia po błędzie. Nie używaj flagi
„przeczytany” jako stanu analizy. Nie przenoś spamu i niczego nie wysyłaj automatycznie.

## Stan magazynowy: osobny workflow tylko do odczytu
Jeśli źródłem jest Apilo, zacznij od jednego SKU i porównania z panelem
fulfillment. Zweryfikuj, czy API pokazuje faktyczną liczbę opakowań dostępnych
do sprzedaży, a nie stan fizyczny razem z rezerwacjami albo sumę magazynów.
Zapisuj SKU, jednostkę, identyfikator magazynu i czas odczytu.
Brak danych albo błąd API nie oznacza zera. Integracja nie jest jeszcze podłączona.
