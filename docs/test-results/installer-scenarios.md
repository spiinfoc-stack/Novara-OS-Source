# Scénarios de l'installateur

## nodisk (disque=non, réseau=NAT)
- OK    installateur démarré (page Bienvenue) 
- OK    sans disque : l'installation reste bloquée sur Bienvenue (contrôle conservé) 

## offline (disque=oui, réseau=aucun)
- OK    installateur démarré (page Bienvenue) 
- OK    page « Emplacement » atteinte sans Internet 
- OK    page « Clavier » atteinte sans Internet 
- OK    page « Partitions » atteinte sans Internet 

## nat (disque=oui, réseau=NAT)
- OK    installateur démarré (page Bienvenue) 
- OK    page « Emplacement » atteinte 
- OK    page « Clavier » atteinte 
- OK    page « Partitions » atteinte 

## manual (disque=oui, réseau=NAT)
- OK    installateur démarré (page Bienvenue) 
- OK    page « Emplacement » atteinte 
- OK    page « Clavier » atteinte 
- OK    page « Partitions » atteinte 
- OK    éditeur de partitions manuel affiché sans plantage (à vérifier sur la capture) 
