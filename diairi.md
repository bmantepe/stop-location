# Dies abans de comemçar el diari 

# Transportation Data

## Metro

### TMB
- Clean segment-by-segment track data:
  https://developer.tmb.cat/data/recs#trams_linia_metro

### Barcelona Open Data
- Includes metro stations, but the data is less structured and does not include trajectories:
  https://opendata-ajuntament.barcelona.cat/data/ca/dataset/transports

### OpenStreetMap (OSMnx)
- Contains station locations.
- Data quality is lower (e.g. some station names are missing).

---

## Bus

### TMB

**Stops**
- General stop dataset (does not include the lines serving each stop):
  https://developer.tmb.cat/data/parades
- Separate dataset with one line per stop:
  https://developer.tmb.cat/data/parades#parades_linia

**Routes**
- Complete route geometries (not split into segments):
  https://developer.tmb.cat/data/recs#recs

### AMB

Stops can be downloaded as an Excel file containing:
- Stop information
- Geographic coordinates
- Served lines

https://www.ambmobilitat.cat/Principales/busquedaparadas.aspx

### Notes

- AMB includes more stops because it also covers municipalities such as L'Hospitalet and Esplugues.
- TMB is missing some of these peripheral stops.
- Plan:
  - Use the AMB stop dataset.
  - Exclude stops that are only served by night buses (lines starting with `N`).
- Route geometries are not available for non-TMB AMB lines (e.g. line 87), but these lines have relatively low ridership, so this is not considered a major issue.

---

## FGC

### Stops

FGC Open Data provides stop information, but not the list of lines serving each stop:

https://dadesobertes.fgc.cat/explore/assets/gtfs_stops/

gtfs fgc. https://dadesobertes.fgc.cat/explore/assets/gtfs_zip/

### Routes

Route geometries for each line (whole routes, not split into segments):

https://fgc.opendatasoft.com/explore/assets/gtfs_routes/view/

### Processing decisions

- Metro and FGC stations that share the same physical station will be merged into a single node.
- Many suburban FGC services share the same infrastructure within Barcelona. These will either be represented by a single line or merged together.

Equivalent lines:

```text
S3, S4, S8, R50, S9, R53, R5, R6, R60, R63, L8
```

Equivalent lines:

```text
S1, S2
```

Lines kept:

```python
['L6', 'L7', 'L8', 'S1','L12']
```


### Shared Metro–FGC stations

| Metro station | FGC line(s) |
|--------------|-------------|
| Plaça Catalunya | L6, L7 |
| Diagonal / Provença | L6, L7 |
| Av. Carrilet | L8 |
| Espanya | L8 |
| Europa \| Fira | L8 |

estan a l'overleaf

# 20 juliol

Crear nodes del metro. 
Afegir Linies de fgc a parades de tipus metro. 
Decidir que les parades de fgc seran nodes diferents, ecara que linies de fgc puguin estar en parades de metro

He descobert que la L6 no arriba a reina eliseda, pero a les dades de trajectòries de la L6 si que hi arriba -> corregir.
Per tant hem d'afegir la L12 encara que siguin només dos parades, ja que arriba a una destinació que no arriben altres linies
Dels nodes de fgc ens carreguem vallvidriera inferior i superir que 

Considerant si afegir o no les parades fora de bcn. Per exemple a l'hospitalet hi ha certes zones d'oficines. Segurmanet decidir un cop tingui els punts d'interès

# 21 Juliol

Rebut dades de AMB, encara no accessibles degut a servei no disponible
Construir nodes tram. Les dades de ide amb no son bones perque estan desactualitzades -> ocontruirem el map paparada - linia manual igual que el de fgc
Dubte: excloure les parades de Tram que tenen metro de la solució (segurmanet si)
Si que ho fem, pero no modifiquem la seva geometria com en el cas del fgc, ja que pot alterar a les rutes d'enllaç i la llargada de les trajectòries.

['Ernest Lluch','Zona Universitària','Palau Reial','Maria Cristina']
['Fòrum','El Maresme','Selva de Mar','Glòries','Marina','Ciutadella | Vila Olímpica']
['Gorg','Sant Roc','Besòs','Verdaguer']


Començat a buscar dades de punts d'interès de bcn
https://www.institutmetropoli.cat/en/estudi/mobility-survey-on-weekday-2024-emef/?utm_source=chatgpt.com
https://portalrecerca.uab.cat/es/publications/walking-short-distances-the-socioeconomic-drivers-for-the-use-of-/?utm_source=chatgpt.com
https://ce.atm.cat/en/web/observatori/w/repartiment-modal-tipus-despla-comarca-residencia?utm_source=chatgpt.com

https://arxiv.org/abs/2103.15638?utm_source=chatgpt.com
https://www.sciencedirect.com/science/article/pii/S0965856414002419?utm_source=chatgpt.com

lo millor trobat és això: https://www.amb.cat/ca/web/mobilitat/gestio-i-organitzacio/dades/dades-de-fluxos
dades de fluxe per districte, pero els districtes son massa generals


Potser és una bona opció només considerar parades de bus com a possibles parades, i considerar tram/metro nomñes si no hi ha alguna parada de bus a prop
Dades d'AMB són molt semblants a les de TMB pero arriben millor a l'hospitalet i sant adria. Hi ha bastantes més parades per poc més coverage potser renta no fer-ho servir
Començat a generar nodes per bus, pero falten les parades per linia de hos

## 22 de juliol

el paper -A city of cities: Measuring how 15-minutes urban accessibility shapes human mobility in Barcelona- és força bo, i té dades sorbe les zones de destí i les seves frequencues
Les dades no són públiques ja que són de vodafone, però poden ser compartides escrivint-li a aquest senyor https://ajuntament.barcelona.cat/es/organigrama-municipal/organ/Oficina%20Municipal%20de%20Datos

preguntar a ferran -> https://cit.upc.edu/en/portfolio-item/second_phase_vml/

OD data by 10 districts, not granular enough -> https://ropenspain.github.io/spanishoddata/

Idea hexagons + scores
faltaria afegir les geometries de tota la AMB


# 23 de juilol 

Hexagons -> només els creem a bcn i a les de les vores ja hi arribarem, així que les parades candidates seràn properes al centre.
Potser fins i tot filtrar la capa d'hexagonns més propera a la frontera
Score parades -> no contar algo tenint en compte les linies de la parada + distancia altres parades + les linies que tingui. Així una parada amb més linies sera beneficiada. No contar una línia dos cops si té dos parades dins el buffer. 

Aquest paper tenia bona pinta pero fa al reves -> busca ocupar les zones on no hi ha parades : https://onlinelibrary.wiley.com/doi/epdf/10.1155/2020/8853872

Aquest té bona pinta pero no el puc llegir : https://www.sciencedirect.com/org/science/article/abs/pii/S2324993522004699
Demano accés als autors

Aquest tb té pintaca: https://www.emerald.com/jtran/article-abstract/doi/10.1680/jtran.25.00025/1303212/Design-method-of-feeder-bus-network-based-on-belt?redirectedFrom=fulltext



# 24 de juliol

llegit aquest paper i buscar-ne més https://onlinelibrary.wiley.com/doi/full/10.1155/atr/9728885
es bastant útil, pero no considerar integració, només parades als punts de demanda

he inventat 3 destinacions
he creat els edges de les linies de metro i la primera linia de fgc (L6)
no estandaritzem els punts e fgc i les parades de metro, ja que putejen a la projecció de les linies de fgc a lhora de crear els segments

# 25 jul - 7 ago

Escriure correus per conseguir dades
Les de moventis no tenen dades de les destinacions finals, sinó de com arriben a les parades i a les destinacions
Les del paper, encara estic esperant reposta, un cop enviat el document que justifica lús de les dades
Idea -> mantenir stop id, per tal de crear els edges 'recursius després'


# 8 agost

Afegir la columna de stop_id, per aconseguir fer mes facils els temps d'espera del trasbord
A trambesos li falten parts dels recorreguts -> enviar correu a OPENDATA demanant-los
la trajectoria de la linia 7 de la font amb està malament, el que fà que no es porjectin bé les parades
fa falta mirar si les altres tb estan malament i potser es poden 'imputar' desde tmb algunes
les trajectories cicliques no es porjecten bé, ja que al fer-ho el bucle no sap quines aprades són d'anada i quines de tornada


# 9 agost

He provat de fer servir les dades de gtfs de amb, però tenen molt poques linies dins de barcelona, i sobretot tenen línies de la perfifèria
He eliminat algunes linies de bus problmatiques (+2 sentits) i que es trobaven a la periferia.
Altres que si que aportaven valor les he manitingut (88)
a les dades de amb falten parades com les de la linia 115 (eg 1771), parada 32 de la linia 7...
fer un merge amb tmb

el bus 127 te les trajectories d'anada i tornada malament

linies on he trobat probles:

PR3, M27, 65, 34 (només lúltim punt), 114, 155 (i falten parades), 121, 127 (disjoint), 133, 180 es raro crec q falten punts, 196, 197, 34 (nms lultim), 39,52, 59, 65
7, 86, 87, b14, b15, b18, b23, b25, b81, h10, h12, h14, lh1, lh2, m27, v11, v17, v25, v3, v31, v5 (nomes ultima), v7, v9, x1


el que fare sera mantenir la geometria de tmb si es troba en els dos datasets. En el proces tb afegim alguna linia més. No eliminar cap linia de moemnt

------

Per tractar amb les parades que faltaven simplement he fet servir les geografies de l'excel, enlloc de fer un merge excel tmb + amb


# 11 d'agost


hem arreglat el problema de r5py instalant : https://adoptium.net/es/download?link=https%3A%2F%2Fgithub.com%2Fadoptium%2Ftemurin21-binaries%2Freleases%2Fdownload%2Fjdk-21.0.12%252B8%2FOpenJDK21U-jdk_aarch64_mac_hotspot_21.0.12_8.pkg&vendor=Adoptium


Començat el tutorial de r5py. Hi ha una funció que dona temps de trajecte de O a D per diferents modalitats. Un dels inputs importants és l'elevació del terreny. Buscarem dades com ho va fer el ferran per el treball de DMT 

altres alternatives : https://visors.icgc.cat/appdownloads/?c=fmevtmet

r5py requereix un fitxer en format pbf, l'estic buscant a aqui https://download.bbbike.org/osm/bbbike/Barcelona i aqui : https://download.geofabrik.de/europe/spain/cataluna.html
Hem conractat a la gent del tram. Falta part del recorregut peruqe estan en obres. Eliminarem les parades que no estan operatives. EL T4 torna a estar operatiu el 14/09

# 12 Agost

Plantejat fer servir r5py per calcular ruutes mes curtes entre parades - destinacions
Fa falta gtfs, el que comporta inconvenients:
1- GTFS AMB no té les millors linies
2- Solució dependria de la hora

Farem sevir r5py per calcular els camins entre parades de bus properes i per bus interurbà.
Veig que fa linestrings entre vertexs de carrers, no punt a punt exacte, crec que no hi ha solucio

Considerem fer servir iscorones de 5 min, enllco de buffers de 300 m per considerar una parada com a propera. La funcií isochornes retorna un linestring enlloc de multipolygon, la qual cosa no mola. Hem de mirar com convertirho per fer un within.

# 13 d'agost


Hem trobat quer per walk podem fer el multilinestring -> polygon facil
Hem afegit l'elevation model i comprovat que el temps de A -> B != B -> A per pendents
La parada de metro de can serra tenia la ubicació mal posada, enmig d'un edifici, el que feia que no crees be lisochrone, l'he corregit i ara va bé. Quantes més n'hi haura així??
La parada de santa eulalia estvaa sobre una teulada, el que feia que no es creeisn els isochrones
Arreglat els punts que donaven problemes amb els isocrones
Els isocrones no semblen del tot bons ni realistes amb r5py, amb osmxn semblem millors.

També seran millors les rutes amb osmxn?

# 14 agost

provar de fer els iochrones amb osmxn
queden millor, però al fer les routes després superen els 5 minuts
amb         point_grid_resolution=35, millora la forma dels isochornes de r5py, pero tarden molt. SI redueixo molt peta el kernel
solució fer-los amb osmxn i dp filtar les que surtin amb + 5 min

falta executar tot


# 15 d'agost

el punt de la parada 110024 estava malament i feia que no pogues calcular ruta amb alguna parada que te a prop
Algunes parades de bus de amb i de metro tmb tenien els mateixos ids


veig que a vegades r5py calcula temps raros de trajecte i no son reals. He tornat a executar el mateix codi i ha donat temps realistes
he corregit la speed walk a 5 kmh 

He acabat de calcular tots els dedges, dema tocara fer els edges del bus IU i els de egress (almenys preparar)


# 17 d'agist

he creat els edges egress
next edges IU, wait time, afegir pesos a egress, exchange wait...


# 19 d'agost

Fem els edges del bus IU, primer de la city gate a tot i dp entre ells i bidreeccionals. No fem servir el temps que ens donen els outputs de r5py, sino que el calculem ambla distancia ja que podem adaptar el temps als parametres del paper

Tenim alguns problemes amb les parades candidates, al havernhi moltes (sobretot bus) no podem calcular tots els edges entre elles pq tardaria massa. Solucins -> cluster, considerar parades amb +1 linia, eliminar algines línies... 

He reduit les de metro, fgc, i tram peqrque estiguin només a barcelona, però el major probelma és el bus

em peto les linies de bus barri de les solucions, no dels edges

passem de 2235 parades a 1631, el temps esperat de calcular totes les rutes seguei sent 8h, l'hem reduit a la meitat, pero no es suficient. Em carrego les linies interurbanes també, comencen amb L,M,B


# 24 agost

Seguir eliminanr paradees
Alguns busos barri que ens vam deixar
He eliminat les parades de les linies de bus barri i les que tenien només una linia de bus
El temps esperat d'execució és de 2 hores


# 25 agost

he executat les rutes del bus IU
el kenrel peta al aplicar la geometria amb wkt.loads, chucnkejarho pot solucinar-ho
eliminem rutes massa curtes o massa llarges

# 28 d'agost

Aconseguit calcular edges IU bus, però segurament fara faltar reduir mes les conexions pq n'hi ha casi 1M. 
Idees :
 - trahectes > 5 min i < 20.
 - Petar mes parades de la zona de dlat i només pearades amb +2 linies enlloc de +1 

To - do aquesta tarda -> executar i guardae egress
I wait times després

Comencem amb els wait times, els fem per cada mode de tranport per spearat pq alguns ids coincideixen

Els gtfs del metro no se ben bé com estimar wait times per a les parades que tenen més d'una linia
Pensaba que serien els trip ids pero per exempl id 216 no te cap trip id que surti de la l5
Tb hi ha duplciats de direccio i temps, parada com si surtissin +1 a la vegada


Demà continuar amb wait tiemes, fer un comput global de temps i provar de passar ja a neo4j per calcular millor ruta Soltion -> Dest (no fa falta passar IU trajs)


al tram hi ha duplicats, pero com a mínim podem veure be els temps esperats per rutes


# 31 Agost

Seguir amb tram wait times
Arreglar el problema que les ultimes parades nomes tene un sentit i per tant havia perdut els seus wait times
Els IDS de l'excel o coincideixne amb els gtfs. 
La parade 1132 només té arribades a les 7 i el gorg igual. Potser re-descarregar les dades en uns dies

La parada CCML no té cap altra parada a prop, això no es un error

Aclarat com funcionen els gtfs de metro, una mateixa estació té diferents codis per cada línia (stop_ids) i aquests no coincideixen amb els que tenim del geojson

Moltes linies de bus no hi sóm, pero les podem trobar a les dades de tmb

Falten parades de moemnt de tmb (bus)

De metro la l11, l9 i l10 no tenen trips. Me les carrego, pero sempre les podrem tornar a afegir



# 1 set

Molts trips que estan empiricament no hi son en teoria, per la qual cosa no podem obtenir la linia a la que peryanyen, es pot interpolar miramt les parades

Els trips en stop times son curts i es salten quasi totes les parades. Casi tots els errors son de dades de TMB pero les linies B21 B23 B20 tb tenen errors:

B21 8408
b23 107806, 106011, 100560, 8408, 
b20 8408
els recorreguts d'aquestes linies no estan be en general, passen per parades que en realitat no serviexen


# 3 set

ajustat l'excpected wait time basat en https://en.wikipedia.org/wiki/Residual_time
Imputat amb la mitja de la linia
eliminat les linies 116 199 86 102 pq no tenien timestamps

To-do -> re-executar IU bus stops trajs


# 4 set

calculat els costs, tot preparat per passar a neo4j
to-dos -> buscar una font per als pesos de trajecte

# 9 Set

Carregar nodes i edges

LOAD CSV WITH HEADERS FROM "file:///N-Destinations.csv" AS row
MERGE (s:PoI {id: row.poi_name})
SET s += row

i começar a fer queries

# 11 set

No tots els edges han carregat a neo4j, miro perq

alguns edges de metro no han carregar bé perq tenen ids diferens als geojsons de trajectories i de parades, llavors no fan match. FIxejat afegint un map

per als egress, hi havia algunes parades bus-metro que eren iguals i aixo generava isochrones que no corresponien a la parada i per tant parades que haurien de poder arribar a un punt no ho feien

acabat de carregar tot be a neo4j

# 14 set 

installar gds.graph.project per tal de fer djikstra

encara hi ha errors amb la parada 119 de metro i altes que tinguin el mateix id -> corregir exchange edges

tb hi havia un error amb els wait times de metro. com que el join es feia amb nom de parada, les parades amb +1 linia no es duplicaven. fer el join amb. la linia ho soluciona

els edges d'exchange de metro només tenen el walking time, afegire un minut que simbolitza el sortir del metro


# 15 set 

mirar el cost del path que pillo jo

he calculat tots els best paths, on veig que tendeixen a afavorir trajectes en bus més que en metro o alters. Solució -> ajustar la vl
Ajustare les velocitats fent servir les dades de : chrome-extension://efaidnbmnnnibpcajpcglclefindmkaj/https://www.tmb.cat/documents/20182/94438/Dades_Basiques_2026.pdf/9138733c-7491-ae38-1e0e-39b0159027ad?t=1778651029190


per a les de fgc podria fer servit aquests, pero tenen velocitats mes lenetes, 

https://indicadors.institutmetropoli.cat/indicador-1241-velocitat-comercial-servei-fgc

mateixes dades, tot junt

https://ce.atm.cat/es/web/observatori/w/velocidad-comercial-tp?filterCategoryIds=undefined&operationType=AND


arreglat una mica l'impacte, pero el que és més important és linici. tot i aixi les solucions tenen més % edges metro dels que hi ha en realitat

# 19 setembre

començar a mirar la optimització i solució. Al ser el problema força petit (924 * 25) pot ser que no facin falta heuristiques.

preparat els parametres de temps en IU bus, rest time del conductor i frequencia


# 20 setembre 

hem trobat la millor solució
to-do -> comprovar amb algun subset que funcitoni bé i refer el càlcul a mà
tornar a carregar neo4j per retornar els linestrings i plotejar la solució


## 22 setembre

Cambiat els pois èr centroides (més fàcil) i ajustat demand per tal que sigui igual per cada poi i depennedn de freq * bus_cap * hores
Sant Genís dels Agudells -> no troba best path


# 23 de setembre

busco dades de pois
1. Preguntar a en ferran -> li he enviat un correu a la lídia
2. dades de on és la gent i on estudien
3. Dades més detallades zip O - D . Mobilitat onbligada : https://www.idescat.cat/mobilitat/?n=1. taula bona (dest-origen). No prou detallat. V cols -> versions del cens (crec)


# 24 de setembre

idea pois -> tenim demanda per barri, dividir-la per punts d'interès en el districte
seguir buscant papers

buscar dades de picatges ATM : https://www.omc.cat/en/w/transmet-xifres?p_l_back_url=%2Fweb%2Fobservatori%2Fcercador%3Fq%3Dtransm&p_l_back_url_title=Cercador -> no útil

https://ca-sermetra.atm.cat/ca/web/observatori/w/validacions-sti-barcelona-segons-zona


paper : ={New modifications to bus network design methodology}, bona pinta, un autor es el mateix, pero no tinc accés

Design and Implementation of Efficient Transit Networks: Procedure, Case Study and Validity Test}, -> mateixa autora, pero problema completament diferent


# 28 de setembre

El bus feeder network es el problema invers al que necesito, busquem invertint la query

aquest sembla molt semblant, però només considera conectivitat, no destins finals als que arriba : http://sciencedirect.com/science/article/pii/S0957417420309179


# 29 de setemrbe
http://sciencedirect.com/science/article/pii/S0957417420309179 -> no és un problema comparable

https://www.sciencedirect.com/science/article/pii/S0191261523000723 -> no és útil, dissenya un subset de xarxes, que cobreix totes les O-D


# 30 de setembre

https://www.sciencedirect.com/science/article/pii/S0957417421012732 -> té bona pinta

https://www.tandfonline.com/doi/abs/10.1080/23249935.2020.1719547 -> pintaca però no tinc accés

tb té bona pinta : http://researchgate.net/publication/322531321_Multimodal_transit_network_design_in_a_hub-and-spoke_network_framework/link/5a8310810f7e9bda86a1d525/download?_tp=eyJjb250ZXh0Ijp7ImZpcnN0UGFnZSI6InB1YmxpY2F0aW9uIiwicGFnZSI6InB1YmxpY2F0aW9uIn19

# 5 octubre

el paper no era tan bo, dissenyava nomes nodes finals, sense tenir en compte trasbords, pero dissenyabva a la ciutat Origen i a la destí


trobat bones dades de facilities aqui : https://ide.amb.cat/Visor/?locale=en, però no i ha oficines privades

aqui tb hi ha dades interessants, però masses semblants a les de dalt

https://dadesobertes.diba.cat/datasets/cens-dactivitats-i-establiments -> esta truncat

cens comercial bcn : https://opendata-ajuntament.barcelona.cat/data/ca/dataset/cens-locals-planta-baixa-act-economica/resource/38babeec-5c47-43d3-84e7-b13a4b89004f no dona noms ni tipus d'establiments

atles estructura urbana AMB -> https://estructuraurbanacomercial.amb.cat/ -> no donen les dades raw, nms visualitzacions

he netejat bastant el dataset de AMB, pero la majoria son unis
osmx pinta a que pot tenir oficines, seguir investigan

tb llegir mes papers


# 9 octubre

osmxn te oficines i n'estic seleccionant algunes manualment per poder tenir-ne una mica a cada barri. Tb unis i hospitals i bancs si fes falta

# 12 octubre


acabar punts, roddrigo els aprova


# 18 octubre

Reordenar scripts per fer lloc pels nous punts
Amb les dades de demanda dividir-la entre els punts

cp no encaixen amb els barris, fer un mapeig diferent

# 19 oct

mapejat els pois amb cp : https://github.com/inigoflores/ds-codigos-postales/blob/master/data/BARCELONA.geojson

vist que desde mataro no hi ha dades fins a tots els cp, el que vol dir que molts pois estarien sense fer servir.

Opcions:

1. Ignorar los puntos que caen en códigos postales dónde no hay datos

2. Simplemente agregar la demanda total para cada código postal de destino, y estandarizar usando el total de personas que pueden llevar los buses de mataró a barcelona : capacidad del bus * buses/h * horas de servicio. Este paso lo tendría que hacer igualmente, ya que al tener una función objetivo con costes de operador y de usuario, si la demanda fuese superior a la capacidad de los buses (que no es controlado por ninguna restricción) una parte de la ecuación dominaría a la otra.

enviat correu rodrigo demanant consell


# 30 octubre 

demanda estandaritzada (%) i ignorant l'origen, només fent que sigui diferent a barcelona

calcular nous edges egress, amb els nous pois i mirant que els mateixos stop id per diferents stop types no causin problemes : fet

calculat djisktras, he hagut re eliminar lorder by per q sino era massa memoria, pero tenim els paths

to do -> optimització OR i altres linies de bus



# 3 novembre

ortools dona alguns solvers bons, les heuristiques no semblen facils d'aplicar a no ser que siguin manualment

# 5 novembre

creat les primeres solucions amb diferents n stops amb solvers exactes (loop)

1. standard: provar 

Experiment	Solver	Heuristics
1	HiGHS	Default
2	HiGHS	High
3	SCIP	Default
4	SCIP	High
5	SCIP	Very high

tarda una bona estona, especialment per moltes parades, i son moltes comprovacions a fer 8 nstops * 2 solvers * 6 nivels

2. Large neighbourhood search amb el buil in CP Sat

contriut aixo, falta provar


# 6 novembre

he vist que no tots els pois estan a l'output del model
cost matrix li falten  27,54,93 pq no estan a l'egress -> cap problema son points of interest no accessibles, els elimino

corregir pq el cost dels usuaris sigui la suma de la trajectoria en el bus, no el temps gate -> parada a la que baixen
el solver tarda molt : potser reduïr parades de bus encara més

per reduir l'imbalance de oc i uc -> reduir els pesos

# 9 novembre

idea: reduir les rutes per cada poi a les millors (top 100) fet, reduim de 1451812 a 9500 paths (95 pois * 100 rutes) mantenint les millors rutes. 

reduir el 5 < x < 20 a  5 < x < 15  -> fet - reduim de 398442 a 241704 rutes

reduir el nombre de parades : to do

# 10 novembre

top 100 no funcuiona pq pot ser q per una solució algun poi no sigui reacheable
 

# 11 novembre

optimitzat el solver amb l'ordinador de la feina
mha donat heuristiques bones
to-do -> reduïr parades i potser pois també

# 13 novembre

reudït alguns pois
aplicant logica del paper per reduïr numero de parades de bus -> adaptada i tenim 100 punts de bus :)
to-do -> carregar el grpaha neo4j, demand matrix, costmatrix...
a edges egress el poi 45 surt null en algunes entries i no va be al neor4j, tb passar el format a int (o fer que l'id sigui el nom xd)

idea: comparar solucions amb línees que tinguin la mateixa city gate però diferents frequencies (ex: bus teià, alella...)

# 14 novmebre

cambiar poi id -> nom per claredad
afegir parades com a possibles si tenen 4+ parades elles mateixes no només si tenen un exchange a prop amb alguna altra parada. mantenir els 250 m
no hi ha molta diferència, passes de 100 -> 105

# 16 nov

començar a executar les configuracions, les exactes
crec qho he executat llegint les parades que no eren


# 17 nov

les parades de {'SF-LP', 'SF-VL'} no es fan servir ja que no son reachable pel bus IU, pero sembla que si ho són des de SF-PF mirant google maps.
A la velocitat del problema tardes 17 min no 11, llavors es queden filtrades ja que t > 15. Les elimino al stop reduction i torno a carregar el graph

l'exacte amb 6 parades no funciona, ni dp de 3 hores, pero no troba ni best bound,mirem que passa

# 18 nov

fer les runs amb heuristiques i amb 6,7,8 parades
les heuristiques pymoo i hexaly amb poques parades repliquen els resultats calcats als solvers exactes (pymoo fins a 7 i )

# 21 novembre

pymoo GA no convergix tan bé com pymoo NSGA dp de 4 parades, 

faig rerun 4-8 amb 30 seeds per GA, (fet)
i run per 8 parades 30 seed NSGA. (fet)
 Hexaly igual, 30 seed per n = 8 (fet)


# 23 novembre

cambiat codi per acceptar linia com a input

timefold TS SA (potser altres alforitmes) 
timefold TS (fet)
timefold SA (fet)
cpsat lns 7-8 to-do

# 24 novembre

cpsat lns 7-8 (fent)
timefold LA (to-do)
timefols  GD (to-do)
timefold HC (to-do)

busuem altres busos començant per e8 https://territori.gencat.cat/ca/serveis/visors-cartografia/bases-cartografiques/infraestructures-mobilitat/autobusos-interurbans/index.html

# 26 de novembre

buscar altres linies interurbanes, amb noves city gates 

- A6 santcu 
- A1 Sabadell
- A2 - Badia
- 501 montonrnès
- e21 mollet (molt semblant al de dalt)
- e12 vic (mlt smblant als altres dos)
- e15.1 vilanova (bo)




# 27 novembre

reunio amb rodrigo, hem dit que és molt important definir ve els experiments i els hem dividit en diferents. Les hem de formular com a preguntes
avaluar trade off reducció de parades - objectiu

comparar solucions donades pels models vs les parades ja existents
comparar diferents city gates, i dins de cada city gate, diferents perfils de bus, més frequent, més llarg fora de barcelona...
comparar heuristiques amb solucions exactes
les millors heuristiques les podem extrapolar amb numeros de parades candidates superiors
secudari: provar diferents combinacions de ro_u, ro_o

Preguntes:

 - 1. Els problems de routing son complexos computacionalment, per la qual cosa es requereix un filtratge de parades candidates. Quin és el trade-off entre qualitat de la solució i cost computacional? Quin és el límit de parades candidates que pot acceptar un solver exacte (suposem un time-limit aribitrari de 24h)?

 objectiu : mirar l'escalablitat del problema

Experiments : Amb una de les línies de bus considerades (agafarem l'e11 de mataró), estudiarem com es comporten els solvers exactes depenent de quantes parades candidates tingui el solver com a input i de quantes parades volguem que tingui la solució. Per tal de obtenir diferents nombres de parades candidates es revisaran els mètodes de filtratge de parades que s'han aplicat.

Mètode de filtratge actual (adaptació del mètode del paper), que s'ha aplicat a només les parades de bus:

## A - Prefiltratge sobre característiuqes individuals de les parades

Eliminar parades amb una sola línia, i parades que tinguin només línies secundàries com bus barri. Això redueix el num de parades de 2235 a 739

## Capa 2 de filtratge - relacions amb altres parades (adaptació de la llògica del paper)

Quedar-nos només amb parades que tinguin un enllaç amb tram/metro/fgc | tingui enllaç amb parade de bus de 4+ línies | la parada mateixa tingui 4+ línies | no tingui altres parades en un radi de 250 m. 
Amb aquest mètode passem de 739 a 105 parades de bus
total parades : 105(bus) + 110(metro + fgc + tram) = 215

jugant amb el radi podem obtenir més/menys parades, però revisré aquests criteris per veure si hi ha alguna cosa més robusta

output esperat: trobar el 'colze' per decidir el millor numero de parades candidates, i també el límit al que un solver exacte pot arribar. Aquest límit haruia de ser consistent per tots els numeros de parades a la solució. Si fent servir X parades candidates el solver troben una solució abans del temps limit per n = 2 , però no per n= 3 X no és un bon múmero de parades, ja que faria que les dos solucions no fossin comparables. El nombre de parades candidates serà utilitzat en els següents experiments.


- 2. Com es comparen les solucions trobades pel model amb les parades aplicades a les línies reals? Quies són les diferències en les solucions de línies que tenen la mateixa city gate, però diferents perfils?

experiment 1: Solucionar el problema per 3-4 línies per city gate, avaluar la funció objectiu per les parades reals i comparar
experiment 2: comparar les rutes trobades per diferents línies que comparteixen city gate. Comparar funcions objectiu no té gaure sentit ja que origens diferents implica costos d'operadora diferents i frequencies diferents implica diferents demandes i per tant diferents costos d'usuari

- 3. Quines heur¡ísiques aconsegueixen replicar millor els resultats dels solvers exactes?

experiments: provar diferents heuristiques per veure com s'aporiximen a la solució real
output esperat: una llista de millor heurístiques.

- 4. Com varia l'objectiu si afegim més parades candidates.

experiments: escollir les millores heuristiques trobades en l'apartat anterior i mirar com es comporta la funció objectiu amb un número de parades que els solvers exactes no poden resoldre

- 5. (Secudari/opcional) Com varien les solucions si cambeiem els pesos dels costos de la operadora i usuari peruqe sigui diferents a 0.5?

experiments: per una línia/subset de poques línies provar de solucionar el problema amb diferents sets de pesos (max 2, 3 sets) i comparar entre ells tant els seus valors com les rutes resultatnts

output esperat : un pes del cost operadora més gran hauria de constfruïr rutes més curtes un cost de usuari més gran hauria de cosntruïr rutes més llargues/específiques



# 1 des

rodigo dona Okey

revisem la manera de reduïr parades, ara no eliminem les aïllades i podem seleccionar-ne més/menys jugant amb el radi

---------------

After Condition 3, the code stops deciding *which stops are important* and starts deciding *which physical stops to keep*. It uses stop locations to remove nearby lower-priority stops without losing geographic coverage.

### 1. Load and project the stop locations

```python
stop_nodes = pd.read_csv("Nodes/N-Bus-Sol.csv").dropna(
    subset=["id", "geometry"]
).copy()
stop_nodes["geometry"] = stop_nodes["geometry"].map(wkt.loads)
stop_nodes = gpd.GeoDataFrame(
    stop_nodes, geometry="geometry", crs="EPSG:4326"
).to_crs("EPSG:25831").set_index("id")
```

`N-Bus-Sol.csv` contains the ID and point geometry for each interurban stop. The geometry is stored as text, so `wkt.loads` turns it into a spatial point. The source coordinates are longitude and latitude (`EPSG:4326`); the code converts them to `EPSG:25831`, a projected coordinate system where distances are in meters.

The final `set_index("id")` makes it easy to look up a stop’s point by its ID.

This uses **straight-line distance between stop points**. It does not use the exchange path lengths, because those describe routes between an interurban stop and a *local bus* stop—not distances between two interurban stops.

### 2. Define the complete set of stops to consider

```python
all_origins = set(stop_nodes.index)
rail_origins &= all_origins
bus_interchange_origins &= all_origins
```

`all_origins` is the set of interurban stop IDs that have geometry in the nodes file. The two following lines limit the rail and bus-interchange groups to those same IDs, so the sets refer to valid candidate stops.

A consequence is that a row with a missing geometry is excluded by `dropna` and won’t be considered. If every stop must be included, check for missing geometries before dropping those rows.

### 3. Add rail stops to the kept set first

```python
keep_stops_set = set(rail_origins)
```

Rail-interchange stops are treated as **mandatory anchors**: they’re kept regardless of how close they are to one another. The greedy selection that follows compares other stops against these anchors.

### 4. Rank every other stop by priority

```python
ranked_candidates = sorted(
    all_origins - keep_stops_set,
    key=lambda stop_id: (
        stop_id in bus_interchange_origins,
        int(origin_bus_line_counts.get(stop_id, 0)),
        str(stop_id),
    ),
    reverse=True,
)
```

This sorts the stops that aren’t already-kept rail stops, in this order:

1. Stops in `bus_interchange_origins` come first.
2. Within that group, stops with more local bus lines at the stop come first.
3. The stop ID breaks ties, making the result repeatable.

The local-line count is used as a **ranking**, not a cutoff here. So an isolated stop with few lines still gets a chance to be retained later.

### 5. Greedily add stops that are far enough away

```python
for stop_id in ranked_candidates:
    if not keep_stops_set:
        keep_stops_set.add(stop_id)
        continue

    distance_to_kept = stop_nodes.loc[
        sorted(keep_stops_set), "geometry"
    ].distance(stop_nodes.at[stop_id, "geometry"]).min()

    if distance_to_kept > REDUNDANCY_RADIUS_M:
        keep_stops_set.add(stop_id)
```

For each stop, the code calculates its distance to **every stop already kept**, then takes the nearest one.

- If it is farther than `REDUNDANCY_RADIUS_M` from the nearest kept stop, it is added.
- If it is within the radius, it is treated as redundant and not added. Since higher-priority stops are considered first, the nearby stop already kept is the preferred representative of that cluster.
- If there are no kept stops yet, the first candidate is added.

For example, with a radius of 300 m, a 3-line stop 600 m from all retained stops is kept to maintain coverage. If it is 150 m from a higher-priority retained stop, it is omitted.

### 6. Make the final lists

```python
keep_stops = sorted(keep_stops_set)
remove_stops = sorted(all_origins - keep_stops_set)
```

These are the IDs you can use downstream. Sorting them makes the output consistent between runs.

### 7. Check the resulting coverage

```python
kept_geometries = stop_nodes.loc[keep_stops, "geometry"]
nearest_kept_distance_m = stop_nodes["geometry"].apply(
    lambda geometry: kept_geometries.distance(geometry).min()
)
```

This calculates, for each original stop, the distance to its nearest retained stop. A retained stop has distance zero to itself; a removed stop should be within `REDUNDANCY_RADIUS_M` of a retained stop.

```python
print("Total stops:", len(all_origins))
print("Kept stops:", len(keep_stops))
print("Removed stops:", len(remove_stops))
print(
    "Maximum distance from any original stop to a kept stop:",
    f"{nearest_kept_distance_m.max():.1f} m",
)
```

The last figure is a coverage check. It should be at most the radius, assuming the stop geometries are available and the distance calculation ran successfully.

**Tuning:** increasing `REDUNDANCY_RADIUS_M` generally keeps fewer stops and permits a wider gap to the nearest retained stop. Decreasing it keeps more stops and tighter spacing. `MIN_BUS_LINES` affects which stops qualify as bus interchanges; the actual local-line count also affects their priority in the ranking.


---------------


tots els sumaris obtinguts fins ara són inútils. 
farem que el radi (n parades) sigui un parametre dels solvers, per tant, toca 
- tornar a calcular edges aegress, i dp seran filtrats abans del solver
- tornar a correr el djikstra
- tornar a recalcular cost matrix
- modificar la lectura de les dades i aplicar el filtre

