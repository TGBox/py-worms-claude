"""One German sentence per weapon for the weapon menu (plan 3, 17.3).

Kept apart from the catalog so the catalog stays about numbers. A `WeaponDef.description` (for
example from a mod) wins over this table.
"""

DESCRIPTIONS: dict[str, str] = {
    # Artillery
    "bazooka": "Rakete, die vom Wind abgelenkt wird und beim Aufprall explodiert.",
    "homing": "Erst ein Ziel anklicken, dann abfeuern: Die Rakete steuert selbst darauf zu.",
    "mortar": "Schwere Granate, die beim Aufprall in brennende Splitter zerfällt.",
    "grenade": "Springt über den Boden und explodiert nach dem eingestellten Zünder.",
    "cluster": "Granate, die beim Zünden in mehrere kleine Sprengsätze zerplatzt.",
    "banana": "Riesige Fruchtbombe: zerplatzt in Teile, die selbst noch einmal kräftig explodieren.",
    "molotov": "Zerschellt beim Aufprall und setzt die Umgebung in Brand.",
    "gasgrenade": "Hüllt die Gegend in eine Giftwolke, die jede Runde ein wenig Schaden macht.",
    # Rifles
    "shotgun": "Zwei Schüsse pro Zug, schnurgerade, gut auf kurze bis mittlere Entfernung.",
    "uzi": "Eine Salve vieler kleiner Kugeln, die Würmer Stück für Stück wegschiebt.",
    "minigun": "Noch längere Salve als die Uzi: wenig Schaden pro Kugel, viel Schubkraft.",
    "sniper": "Ein einzelner, sehr genauer Schuss mit hohem Schaden.",
    "bow": "Pfeil mit Bogenflug: wird geladen wie die Bazooka, trifft punktgenau.",
    # Melee
    "firepunch": "Feuerfaust nach oben: wirft den Wurm vor dir in die Luft.",
    "baseball": "Ein Schlag in Zielrichtung, der Würmer weit fortschleudert – gern ins Wasser.",
    # Placed
    "dynamite": "Ablegen und weglaufen: explodiert nach fünf Sekunden mit großer Wucht.",
    "mine": "Wird abgelegt und geht hoch, sobald sich ein Wurm nähert.",
    "stickymine": "Wird geworfen und klebt dort, wo sie aufkommt, bis ein Wurm vorbeikommt.",
    # Air
    "airstrike": "Ein Flugzeug wirft über dem angeklickten Punkt eine Reihe Raketen ab.",
    "fridges": "Statt Raketen fallen Kühlschränke vom Himmel. Wuchtig und albern.",
    "napalm": "Ein Flugzeug verteilt brennendes Napalm über dem Ziel.",
    "piano": "Ein Klavier stürzt auf den angeklickten Punkt und schlägt sich durch den Boden.",
    # Animals
    "sheep": "Ein Schaf läuft los und hüpft über Hindernisse. Leertaste lässt es explodieren.",
    "cake": "Langsamer Kuchen auf Beinen mit besonders großer Explosion. Leertaste zündet.",
    "bunny": "Häschen, das in großen Sprüngen davonhoppelt. Leertaste zündet.",
    "rocketsheep": "Fliegendes Schaf: mit Links/Rechts lenken, Leertaste zündet.",
    "mole": "Gräbt sich durch die Erde und explodiert am Ende des Tunnels.",
    "bees": "Ein Schwarm Bienen sucht sich selbst die nächsten Gegner.",
    # Crazy
    "kamikaze": "Der Wurm fliegt in Zielrichtung los und opfert sich in einer großen Explosion.",
    "duck": "Eine Gummiente, die lange herumhüpft, bevor sie quietschend explodiert.",
    "blackhole": "Öffnet ein schwarzes Loch, das Würmer anzieht, und verpufft dann.",
    "swap": "Wo die Granate landet, tauscht dein Wurm den Platz mit dem nächsten Wurm.",
    "disco": "Eine Diskokugel, die mit bunten Strahlen auf Würmer in der Nähe schießt.",
    "gravity": "Kehrt die Schwerkraft kurz um: Alle Würmer heben ab.",
    "balloon": "Ein Ballon mit Bombe steigt auf. Mit Links/Rechts lenken, Leertaste lässt fallen.",
    "magnet": "Ein Magnet, der Würmer in seiner Nähe zu sich zieht.",
    "wand": "Verzaubert den getroffenen Wurm für eine Weile in einen Frosch.",
    "confetti": "Viel Konfetti, kaum Schaden: für den großen Auftritt.",
    # Tools
    "teleport": "Bringt deinen Wurm an den angeklickten Punkt.",
    "girder": "Setzt ein unzerstörbares Brückenteil. Drehen mit Q/E oder dem Mausrad.",
    "rope": "Am Seil schwingen: Hoch/Runter zum Ein- und Ausholen, Springen lässt los.",
    "bungee": "Beim Fallen fängt ein Gummiseil den Wurm auf, bevor er aufschlägt.",
    "jetpack": "Fliegen mit begrenztem Treibstoff: Hoch gibt Schub, Links/Rechts lenkt.",
    "blowtorch": "Brennt einen waagerechten Tunnel in Zielrichtung.",
    "jackhammer": "Bohrt senkrecht nach unten durch den Boden.",
    "drill": "Gräbt einen Tunnel in Zielrichtung, auch schräg.",
    "parachute": "Öffnet beim Fallen einen Schirm: kein Fallschaden, langsam zu Boden.",
    "lowgravity": "Für diesen Zug wenig Schwerkraft: höhere Sprünge, weitere Würfe.",
    "doubledamage": "Die nächste Waffe in diesem Zug macht doppelten Schaden.",
    "fastwalk": "Dein Wurm läuft in diesem Zug doppelt so schnell.",
    "lasersight": "Ein Laserstrahl zeigt, wohin Gewehre und Wurfwaffen zielen.",
    "selectworm": "Wähle selbst, welcher Wurm diesen Zug spielt.",
    "skipgo": "Diesen Zug auslassen.",
    "surrender": "Das Team gibt auf.",
}


def describe(key: str, own: str = "") -> str:
    return own or DESCRIPTIONS.get(key, "")
