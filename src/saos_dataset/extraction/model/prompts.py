"""Pinned extraction defaults, prompts and feature definitions."""


DEFAULTS = {
    "version": "saos-extraction-33",
    "chunk_characters": 6000,
    "context_characters": 600,
    "system_one": {
        "model": "Remek/basal-2.0-4.5B",
        "revision": "e5ba9149760d99b73b1963d8e0ccf948b58afacb",
        "mode": "eager",
        "device": "cpu",
        "template_prefix": "off",
        "context_overflow": "refuse",
    },
    "language": "pl",
    "questions": {
        "extraction": {
            "instructions": "Dla każdego pola wybierz fragment źródła odpowiadający na jego pytanie. "
            "Zachowaj negacje, osobę i czas. Nie dopisuj faktów. Opisuj osoby dochodzące "
            "świadczenia w bieżącej sprawie. Rozróżniaj oznaczenia osób, również numery "
            "w nawiasach przy takich samych inicjałach. Nie przypisuj powodowi obrażeń "
            "jego dziecka lub innej osoby. Przy kilku powodach uwzględnij ich własne szkody, "
            "bez domyślania brakujących opisów. Same wskazania dowodów, przesłuchań "
            "i słowo Bezsporne nie opisują szkody. "
            "Pomiń kwoty, wynik sprawy i uzasadnienie wysokości świadczenia. "
            "Nie kopiuj fragmentu do pola, na którego pytanie nie odpowiada. "
            "Jeśli brak odpowiedzi, wybierz not stated.",
            "field_suffix": "",
        },
        "prior_payment": {
            "instructions": "Czy wskazana oceniana_kwota jest kwotą świadczenia głównego faktycznie "
            "wypłaconą przed bieżącym wyrokiem osobom wskazanym jako beneficjenci? "
            "Oceniaj tylko tę konkretną liczbę w podanym fragmencie, nawet jeżeli są inne kwoty. "
            "Ma to być łączne wcześniejsze świadczenie dla wszystkich wskazanych beneficjentów. "
            "Jeżeli fragment dotyczy tylko jednego z kilku beneficjentów, pojedynczego "
            "składnika lub dopłaty bez łącznej sumy, odpowiedz nie. "
            "Nie uznawaj za wypłatę żądania, kwoty dopiero zasądzonej, samego przyznania "
            "świadczenia bez potwierdzenia zapłaty, pozostałego salda, odsetek, kosztów "
            "ani zapłaty na rzecz innej osoby. Przy wypłacie na osobę musi być jawna "
            "liczba uprawnionych, a oceniana_kwota ma oznaczać ich łączne wcześniejsze "
            "świadczenie. Nie sumuj ani nie przeliczaj kwot. Jeśli nie można tego "
            "potwierdzić, odpowiedz nie."
        },
        "instance": {
            "instructions": "W której instancji zapadł ten wyrok? Wymagaj informacji o etapie "
            "postępowania. Nie wnioskuj wyłącznie z poziomu ani nazwy sądu. Przy "
            "braku dowodu wybierz nieustalona.",
            "criteria": {
                "pierwsza": "Pierwsza instancja.",
                "druga": "Druga instancja: rozpoznanie apelacji.",
                "nieustalona": "Brak jednoznacznej informacji o instancji.",
            },
        },
    },
}



METADATA_FIELDS = (
    "judgment_year",
    "court_type",
    "instance",
    "court_seat",
    "court_locality_size",
    "injured_party_count",
    "prior_payment",
)



MODEL_FILES = [
    "model*.safetensors",
    "model.safetensors.index.json",
    "config.json",
    "generation_config.json",
    "tokenizer*.json",
    "tokenizer.model",
    "special_tokens_map.json",
    "added_tokens.json",
    "vocab.json",
    "merges.txt",
    "chat_template.jinja",
    "basal.json",
    "CALIBRATION*.json",
]
