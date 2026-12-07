# Spec Delta

## ADDED Requirements

### Requirement: Filtro por la obra social nombrada
Cuando la pregunta nombra una obra social o prepaga, la búsqueda SHALL recuperar, entre los documentos de cobertura, solo el de esa obra social. Si la nombrada no tiene documento en el corpus, MUST NOT recuperar ningún documento de cobertura. Los documentos de otras categorías se recuperan igual que antes, siempre con el filtro de vigencia.

#### Scenario: Obra social del corpus
- **WHEN** se pregunta "Tengo OSDE, ¿me cubren la OCT?"
- **THEN** entre los recuperados está la cobertura de OSDE y no aparece la de ninguna otra obra social

#### Scenario: Obra social que no está en el corpus
- **WHEN** se pregunta "Tengo Medifé, ¿me atienden?"
- **THEN** no se recupera ningún documento de cobertura y, sin otro documento que supere el umbral, la respuesta es el fallback

#### Scenario: Pregunta sin obra social
- **WHEN** la pregunta no nombra ninguna obra social
- **THEN** la búsqueda recupera lo mismo que antes, solo con el filtro de vigencia
