from ats_checker.text import canonical, find_phrase, normalize, stem, tokenize


def test_tokenize_keeps_tech_names():
    assert tokenize("C++, C#, Node.js and CI/CD") == ["c++", "c#", "node.js", "and", "ci/cd"]


def test_synonyms_are_canonicalised():
    assert canonical("JS") == "javascript"
    assert canonical("k8s") == "kubernetes"


def test_find_phrase_whole_words_only():
    text = normalize("Experience with Java and Spring Boot")
    assert find_phrase("java", text)
    assert find_phrase("spring boot", text)
    assert not find_phrase("javascript", text)


def test_stem():
    assert stem("developing") == stem("developed") == "develop"
    assert stem("companies") == "company"
