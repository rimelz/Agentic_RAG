-- Données réelles. Chaque ligne porte l'adresse de la source qui permet de la vérifier.

INSERT INTO types_arnaque (id, nom, description) VALUES
(1, 'Système de Ponzi classique', 'Les gains des premiers investisseurs sont payés avec l''argent des suivants.'),
(2, 'Système de Ponzi en cryptomonnaie', 'Un système de Ponzi présenté comme un placement en cryptomonnaie.'),
(3, 'Fraude crypto hors Ponzi', 'Détournement de fonds ou tromperie sur une plateforme ou un actif numérique.');

INSERT INTO affaires (id, type_id, nom, annee_effondrement, montant_millions_usd, victimes, source_url) VALUES
(1, 1, 'Charles Ponzi',      1920,    15,   40000, 'https://fr.wikipedia.org/w/index.php?title=Charles_Ponzi&oldid=239923791'),
(2, 1, 'Bernard Madoff',     2008, 65000,   40930, 'https://fr.wikipedia.org/w/index.php?title=Bernard_Madoff&oldid=242244802'),
(3, 1, 'Stanford Financial', 2009,  7000,   30000, 'https://www.courthousenews.com/allen-stanford-sentencedto-110-years-in-prison/'),
(4, 1, 'Petters Group',      2008,  3650,    NULL, 'https://www.nbcnews.com/news/amp/wbna36268076'),
(5, 1, 'ZeekRewards',        2012,   900,  900000, 'https://www.justice.gov/usao-wdnc/pr/former-zeekrewards-ceo-sentenced-more-14-years-operating-900-million-internet-ponzi'),
(6, 2, 'OneCoin',            2017,  4000, 3000000, 'https://fr.wikipedia.org/w/index.php?title=OneCoin&oldid=242042229'),
(7, 2, 'BitConnect',         2018,  2400,    NULL, 'https://www.justice.gov/usao-sdca/pr/us-promoter-foreign-cryptocurrency-company-sentenced-prison-role-fraud-scheme'),
(8, 3, 'FTX',                2022, 11000,    NULL, 'https://www.axios.com/2024/03/28/sam-bankman-fried-ftx-prison-sentence'),
(9, 3, 'Terraform Labs',     2022, 40000,    NULL, 'https://www.nbcnews.com/world/asia/crypto-founder-kwon-sentenced-15-years-prison-40-billion-collapse-rcna248790');

INSERT INTO condamnations (affaire_id, personne, role, annee, peine_mois, source_url) VALUES
(1, 'Charles Ponzi',          'Fondateur',                       1920,   60, 'https://fr.wikipedia.org/w/index.php?title=Charles_Ponzi&oldid=239923791'),
(2, 'Bernard Madoff',         'Fondateur',                       2009, 1800, 'https://fr.wikipedia.org/w/index.php?title=Bernard_Madoff&oldid=242244802'),
(2, 'Peter Madoff',           'Responsable de la conformité',    2012,  120, 'https://www.justice.gov/archive/usao/nys/pressreleases/December12/PeterMadoffSentencing.php'),
(2, 'Daniel Bonventre',       'Directeur des opérations',        2014,  120, 'https://fortune.com/2016/04/20/madoff-employees-jail/'),
(2, 'Annette Bongiorno',      'Employée',                        2014,   72, 'https://fortune.com/2016/04/20/madoff-employees-jail/'),
(2, 'JoAnn Crupi',            'Employée',                        2014,   72, 'https://fortune.com/2016/04/20/madoff-employees-jail/'),
(2, 'Jerome O''Hara',         'Programmeur',                     2014,   30, 'https://fortune.com/2016/04/20/madoff-employees-jail/'),
(2, 'George Perez',           'Programmeur',                     2014,   30, 'https://fortune.com/2016/04/20/madoff-employees-jail/'),
(3, 'Allen Stanford',         'Président',                       2012, 1320, 'https://www.justice.gov/archives/opa/pr/allen-stanford-sentenced-110-years-prison-orchestrating-7-billion-investment-fraud-scheme'),
(3, 'James Davis',            'Directeur financier',             2013,   60, 'https://www.justice.gov/archives/opa/pr/former-chief-financial-officer-stanford-financial-group-entities-sentenced-prison-role-fraud'),
(3, 'Laura Pendergest-Holt',  'Directrice des investissements',  2012,   36, 'https://www.justice.gov/criminal/vns/caseup/holt-lopez-kuhrt.html'),
(4, 'Tom Petters',            'Fondateur',                       2010,  600, 'https://www.nbcnews.com/news/amp/wbna36268076'),
(5, 'Paul Burks',             'Directeur général',               2017,  176, 'https://www.justice.gov/usao-wdnc/pr/former-zeekrewards-ceo-sentenced-more-14-years-operating-900-million-internet-ponzi'),
(6, 'Sebastian Greenwood',    'Cofondateur',                     2023,  240, 'https://www.justice.gov/usao-sdny/pr/co-founder-multibillion-dollar-cryptocurrency-scheme-onecoin-sentenced-20-years-prison'),
(6, 'Mark Scott',             'Avocat',                          2024,  120, 'https://www.justice.gov/usao-sdny/pr/former-law-firm-partner-sentenced-10-years-prison-laundering-400-million-onecoin-fraud'),
(7, 'Glenn Arcaro',           'Promoteur principal',             2022,   38, 'https://www.justice.gov/usao-sdca/pr/us-promoter-foreign-cryptocurrency-company-sentenced-prison-role-fraud-scheme'),
(8, 'Sam Bankman-Fried',      'Fondateur',                       2024,  300, 'https://www.axios.com/2024/03/28/sam-bankman-fried-ftx-prison-sentence'),
(8, 'Caroline Ellison',       'Directrice d''Alameda Research',  2024,   24, 'https://www.axios.com/2024/09/24/caroline-ellison-ftx-prison'),
(9, 'Do Kwon',                'Fondateur',                       2025,  180, 'https://www.nbcnews.com/world/asia/crypto-founder-kwon-sentenced-15-years-prison-40-billion-collapse-rcna248790');
