# Research corpus source register

This is a survey of useful public sources, not an exhaustive inventory of the Internet. "Collected" means actual source records were fetched and sampled into this repository; "candidate" means the source was identified but its content has not been harvested for this corpus. Further acquisition should follow the field/subfield hierarchy rather than availability or search popularity.

## Science and engineering

| Source | Coverage and role | Status / terms |
|---|---|---|
| [OpenAlex](https://openalex.org/) / [topic classification data](https://github.com/ourresearch/openalex-topic-classification/tree/98df3b96c36128819075dd86949c9f18411fab40/v2/data) | Broad academic fields, subfields and topic vocabulary | Collected taxonomy, CC0; works collection pending. |
| [arXiv](https://arxiv.org/category_taxonomy) / [arxiv-pulse](https://github.com/leonardocppn/arxiv-pulse/tree/9f84e565cb2992c99fab0273cce2e5cdb0918845) | Physics, astrophysics, mathematics, computer science, statistics, quantitative biology, engineering | Collected a limited bibliographic title sample (physics/CS/statistics); source mirror has no declared licence; no abstracts or papers copied. Broad category coverage pending. |
| [NASA ADS](https://ui.adsabs.harvard.edu/) | Astronomy, astrophysics and related physics | Candidate; API/authentication and reuse terms to verify. |
| [PubMed](https://pubmed.ncbi.nlm.nih.gov/) / [MeSH](https://www.nlm.nih.gov/mesh/meshhome.html) / [Europe PMC](https://europepmc.org/RestfulWebService) | Medicine and life sciences, specialties, controlled indexing vocabulary | Candidate; source metadata and article-level content rights differ. |
| [bioRxiv / medRxiv API](https://api.biorxiv.org/) | Biological and clinical specialties with source categories | Candidate; preprint-specific licences, distinguish peer-reviewed papers. |
| [ChemRxiv](https://chemrxiv.org/) / [ChEBI](https://www.ebi.ac.uk/chebi/) | Chemistry subfields, substances and structured vocabulary | Candidate; verify each source's data and text terms. |
| [Gene Ontology](https://geneontology.org/) / [AGROVOC](https://www.fao.org/agrovoc/) | Biology processes, functions, agriculture and ecology vocabulary | Candidate; separate terminology from papers; retain attribution. |
| [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) / [DataCite](https://support.datacite.org/docs/api) | Cross-disciplinary publication and dataset metadata | Candidate; preserve source licence links; no assumption of abstract redistribution. |
| [Olivetti Group cross-domain exploration](https://github.com/olivettigroup/cross-domain-exploration/tree/dfba5d083c6c201fb5c42c2a27221bc0d767daf1) | Materials science titles by author-keyword-derived gold clusters | Collected title-only sample; [datasheet](https://github.com/olivettigroup/cross-domain-exploration/blob/dfba5d083c6c201fb5c42c2a27221bc0d767daf1/domain-dataset/datasheet.md), CC BY-NC 4.0. |
| [A. Kastrin, literature-based discovery](https://github.com/akastrin/ida2025lbd/tree/7f5df6c4fa2b070cd3d422dda0349be8b380dcb3) | Reproduced CrossBee-style magnesium and migraine collections | Collected title-only benchmark; code MIT, source-paper rights remain separate. Not the historical gold-standard split. |

## Arts, design and culture

| Source | Coverage and role | Status / terms |
|---|---|---|
| [Art Institute of Chicago public API data](https://github.com/art-institute-of-chicago/api-data/tree/0e195caa5d9fbbf84c362315b29216116ffdd360) | Visual art, design, textiles, photography and other catalog records | Collected title metadata only; respect [open-access terms](https://www.artic.edu/open-access) and per-record notices. |
| [Getty Art & Architecture Thesaurus](https://www.getty.edu/research-conservation/tools-databases/vocabularies/) | Techniques, materials, styles, work types and cultural vocabulary | Candidate; ODC-BY 1.0; use scope notes and terms, not literature volume. |
| [National Gallery of Art](https://github.com/NationalGalleryOfArt/opendata) / [The Met](https://github.com/metmuseum/openaccess) / [Smithsonian Open Access](https://www.si.edu/openaccess) / [Cleveland Museum of Art](https://github.com/ClevelandMuseumArt/openaccess) | Diverse objects, art and design collections and catalog metadata | Candidate; check individual image and text rights, including CC0 metadata. |
| [MTG-Jamendo](https://github.com/MTG/mtg-jamendo-dataset/tree/cafd8e20c265ed84f1e61f1c875327971f43a62f) | Music genre-tagged track metadata | Collected single-genre title records; metadata CC BY-NC-SA 4.0, noncommercial research only. No audio or lyrics. |
| [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_Database/Download) / [Free Music Archive](https://github.com/mdeff/fma) | Musical works, recordings, genre and instrument metadata | Candidate; distinguish database terms and recording-specific licences. |
| [Genre2Movies](https://github.com/google-research-datasets/genre2movies/tree/73b8f5047393e73ed91a349df8bd010632cad070) | Film genre annotations from Wikidata, on MovieLens titles | Collected single-genre title records; Google LLC, CC BY 4.0. |
| [Europeana](https://www.europeana.eu/en) / [DPLA](https://dp.la/) / [Library of Congress collections](https://www.loc.gov/collections/) | Film, performance, dance, theater, photography, design and cultural artifacts | Candidate; collection- and object-level rights; favor nonliterary work types. |
| [Project Gutenberg](https://www.gutenberg.org/) / [Open Library](https://openlibrary.org/developers/dumps) | Literary works and bibliographic metadata | Candidate; use only a distinct literature field, separate poetry, fiction, drama and essays; check jurisdiction-specific public domain and metadata terms. |

## Business and economics

| Source | Coverage and role | Status / terms |
|---|---|---|
| [NBER working paper metadata, bldavies/nberwp](https://github.com/bldavies/nberwp/tree/d57fbc5e2233c654c7a7576676ef6b7c95ad723d) | Economics, finance, innovation, labor, public policy, industrial organization | Collected single-program title records; CC0 metadata per source README. |
| [RePEc](https://repec.org/) / [OpenAlex business and management](https://openalex.org/) | Management, economics, entrepreneurship, marketing, operations, strategy | Candidate; bibliographic metadata and source terms, separate working papers and publications. |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) / [USPTO open data](https://data.uspto.gov/) | Actual business practice, company filings, patents and innovation | Candidate; respect access policies, exclude personal information, verify document terms. |
| [World Bank open data](https://data.worldbank.org/) / [OECD data](https://www.oecd.org/en/data.html) | Economic indicators, industries and public-sector practice | Candidate; numerical data and conceptual text are distinct; retain definitions and dataset licences. |

### Acquisition policy

Prioritize reliable source-specific classifications over author-created links. Collect a comparable sample within each subfield across time; record the actual count and source limitations, avoid splitting one work into multiple votes, deduplicate DOI and other canonical IDs, and retain the original source labels. Do not claim a full field has been sampled until there are actual records for it. Collect abstracts or descriptions only where allowed; keep metadata, text, derived statistics, and media permissions separate. Check each source's terms before expanding or using derived indexes commercially. No automated source fetches happen at runtime.

## Web archives

| Source | Coverage | Status |
|---|---|---|
| [Common Crawl](https://commoncrawl.org/get-started) | WET plaintext web snapshots | Local streaming collector added; live acquisition pending. Archive availability is not a content licence. |
| [Wayback CDX](https://github.com/internetarchive/wayback/tree/master/wayback-cdx-server) | Targeted historical captures | Ingestion implemented (`wayback_collect.py`, graph-only output); no live run yet. Respect exclusions and access limits. |
