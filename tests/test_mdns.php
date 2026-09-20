<?php
/* Le parseur mDNS du plugin, éprouvé sur des paquets construits à la main.
 *
 * Les trois fonctions sont extraites du fichier de classe au moment du test :
 * la classe entière a besoin du coeur de Jeedom, mais ces fonctions-là ne
 * dépendent de rien, et on préfère éprouver le vrai code plutôt qu'une copie
 * qui aurait vieilli de son côté.
 */

$source = file_get_contents(__DIR__ . '/../core/class/recalbox.class.php');
$extraites = '';
foreach (array('requeteMdns', 'lireReponseMdns', 'lireNomDns') as $nom) {
    $debut = strpos($source, 'private static function ' . $nom . '(');
    if ($debut === false) {
        fwrite(STDERR, "fonction introuvable : $nom\n");
        exit(1);
    }
    $niveau = 0;
    $fin = $debut;
    for ($i = strpos($source, '{', $debut); $i < strlen($source); $i++) {
        if ($source[$i] === '{') {
            $niveau++;
        } elseif ($source[$i] === '}') {
            if (--$niveau === 0) {
                $fin = $i;
                break;
            }
        }
    }
    $extraites .= str_replace('private static', 'public static',
        substr($source, $debut, $fin - $debut + 1)) . "\n";
}
eval('class T { ' . $extraites . ' }');

function nomDns($nom)
{
    $out = '';
    foreach (explode('.', trim($nom, '.')) as $e) {
        $out .= chr(strlen($e)) . $e;
    }
    return $out . "\0";
}

/* La question, telle qu'on la pose au réseau. */
$q = T::requeteMdns('_ssh._tcp.local', 12);
$entete = unpack('nid/nflags/nqd/nan/nns/nar', substr($q, 0, 12));
assert($entete['qd'] === 1, 'une question attendue');
$pos = 12;
assert(T::lireNomDns($q, $pos) === '_ssh._tcp.local', 'nom de la question');
$fin = unpack('ntype/nclasse', substr($q, $pos, 4));
assert($fin['type'] === 12 && $fin['classe'] === 0x8001, 'PTR + réponse en unicast');
echo "question mDNS          : ok\n";

/* Une réponse : un PTR vers un service, un A pour l'hôte, un second A désigné
   par un pointeur de compression. */
$nomHote = nomDns('RECALBOX.local');
$corps = nomDns('_ssh._tcp.local')
    . pack('nnNn', 12, 1, 120, strlen(nomDns('RECALBOX._ssh._tcp.local')))
    . nomDns('RECALBOX._ssh._tcp.local');
$decalageHote = 12 + strlen($corps);
$corps .= $nomHote . pack('nnNn', 1, 1, 120, 4) . inet_pton('192.168.1.42');
$corps .= pack('n', 0xC000 | $decalageHote) . pack('nnNn', 1, 1, 120, 4) . inet_pton('192.168.1.43');
$paquet = pack('nnnnnn', 0, 0x8400, 0, 3, 0, 0) . $corps;

$trouves = T::lireReponseMdns($paquet);
assert(isset($trouves['RECALBOX']), 'hôte reconnu, suffixe .local retiré');
assert($trouves['RECALBOX'] === '192.168.1.43', 'pointeur de compression suivi');
echo "réponse mDNS           : ok\n";

/* Une adresse d'auto-configuration ne mène nulle part : on ne la retient pas. */
$paquet2 = pack('nnnnnn', 0, 0x8400, 0, 1, 0, 0)
    . $nomHote . pack('nnNn', 1, 1, 120, 4) . inet_pton('169.254.7.7');
assert(T::lireReponseMdns($paquet2) === array(), 'adresse link-local ignorée');
echo "link-local ignorée     : ok\n";

/* Un paquet tronqué ne doit ni boucler, ni lever d'erreur. */
T::lireReponseMdns(substr($paquet, 0, 30));
echo "paquet tronqué         : ok\n";

echo "\nTous les contrôles passent.\n";
