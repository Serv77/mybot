class Templates:
    _cache = {}

    def __init__(self, lang="en"):
        if lang not in ("en", "ar"):
            lang = "en"
        self._lang = lang
        if lang not in self._cache:
            if lang == "ar":
                from .ar import ArabicMessages
                self._cache[lang] = ArabicMessages()
            else:
                from .en import EnglishMessages
                self._cache[lang] = EnglishMessages()
        self._t = self._cache[lang]

    def __getattr__(self, name):
        return getattr(self._t, name)

    @property
    def lang(self):
        return self._lang


def get_templates(lang="en") -> Templates:
    return Templates(lang)