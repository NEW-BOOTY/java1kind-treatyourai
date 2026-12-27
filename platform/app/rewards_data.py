# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Built-in TreatYourAI reward library.

Preserved exactly (ids, names, tags, ASCII art) from the production v1 site
(site/index.html LIBRARY array, extracted 2026-12-27). Do not edit art here
without updating the source of truth.
"""

BUILTIN_REWARDS = [
    {"id": 'coffee-doughnut', "name": 'Coffee + Doughnut (Flagship)', "tags": 'coffee doughnut donut flagship original', "category": 'flagship', "art": "              ( (\n               ) )\n            .-------.\n            |       |\n            | COFFEE|\n            |_______|\n             \\_____/\n\n          .----------.\n        .'            '.\n       /    .------.    \\ \n      |    /        \\    |\n      |    \\        /    |\n       \\    '------'    /\n        '.            .'\n          '----------'"},
    {"id": 'coffee', "name": 'Coffee', "tags": 'coffee cup caffeine', "category": 'refreshment', "art": "       ( (\n        ) )\n     .______.\n     |      |]\n     \\      /\n      '----'"},
    {"id": 'doughnut', "name": 'Doughnut', "tags": 'doughnut donut sweet', "category": 'refreshment', "art": '          .-""""-.\n        .\'  .--.  \'.\n       /   (    )   \\ \n      |     \'--\'     |\n       \\            /\n        \'.        .\'\n          \'-.__.-\''},
    {"id": 'trophy', "name": 'Trophy', "tags": 'trophy win champion gold', "category": 'achievement', "art": "        ___________\n       '._==_==_=_.'\n       .-\\:      /-.\n      | (|:.     |) |\n       '-|:.     |-'\n         \\::.    /\n          '::. .'\n            ) (\n          _.' '._\n         '-------'"},
    {"id": 'star', "name": 'Gold Star', "tags": 'star gold excellent', "category": 'achievement', "art": '            *\n           / \\ \n      *---/   \\---*\n       \\  GOLD  /\n        \\ STAR /\n         \\    /\n        /  /\\  \\ \n       *  /  \\  *'},
    {"id": 'medal', "name": 'Medal', "tags": 'medal award honor', "category": 'achievement', "art": "         \\  |  /\n          \\ | /\n           \\|/\n        .-------.\n       /  .---.  \\ \n      |  /  1  \\  |\n       \\  '---'  /\n        '-------'"},
    {"id": 'crown', "name": 'Crown', "tags": 'crown king queen royal', "category": 'honor', "art": '       /\\  /\\  /\\ \n      /  \\/  \\/  \\ \n     |   C R O W N  |\n      \\____________/'},
    {"id": 'rocket', "name": 'Rocket Fuel', "tags": 'rocket launch speed fuel', "category": 'compute', "art": '           /\\ \n          /  \\ \n         | /\\ |\n         |/  \\|\n         |    |\n        /|    |\\ \n       / |    | \\ \n         |____|\n          \\  /\n          /\\/\\ \n         /_/\\_\\ '},
    {"id": 'battery', "name": 'Battery Charge', "tags": 'battery charge energy power', "category": 'compute', "art": "      .----------------.\n      | ############## |---.\n      | # FULL POWER # |   |\n      | ############## |---'\n      '----------------'"},
    {"id": 'ram', "name": 'RAM Boost', "tags": 'ram memory boost compute gpu', "category": 'compute', "art": "      .----------------------.\n      |  RAM  +64GB  BOOST   |\n      '----------------------'\n       |  |  |  |  |  |  |  |\n       |  |  |  |  |  |  |  |"},
    {"id": 'heart', "name": 'Heart', "tags": 'heart love thanks', "category": 'appreciation', "art": "        .--.   .--.\n       /    \\ /    \\ \n      |      V      |\n       \\           /\n        '.       .'\n          '-...-'"},
    {"id": 'brain', "name": 'Brain Boost', "tags": 'brain smart intelligence boost', "category": 'compute', "art": "          .-~~~~-.\n        .'        '.\n       /   ~  ~     \\ \n      |  ~  BRAIN ~  |\n       \\   BOOST    /\n        '.        .'\n          '-.__.-'"},
]

REWARD_LEVELS = ["+1", "+10", "+100", "LEGENDARY"]

# Copyright © 2026 Devin B. Royal. All Rights Reserved.
