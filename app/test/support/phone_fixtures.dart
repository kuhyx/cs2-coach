Map<String, dynamic> _gun(
  String id,
  String name,
  int price,
  int damage,
  double armor,
  double falloff,
  double head, {
  int award = 300,
}) => {
  'id': id,
  'name': name,
  'price': price,
  'award': award,
  'damage': damage,
  'armor': armor,
  'falloff': falloff,
  'head': head,
  'pellets': 1,
  'speed': 215,
};

/// /api/gamefacts with the game's own numbers.
Map<String, dynamic> gameFactsJson() => {
  'guns': [
    _gun('ak47', 'AK-47', 2700, 36, 1.55, 0.98, 4),
    _gun('m4a1', 'M4A4', 2900, 33, 1.4, 0.97, 4),
    _gun('awp', 'AWP', 4750, 115, 1.95, 0.99, 4, award: 100),
    _gun('deagle', 'Desert Eagle', 700, 53, 1.864, 0.85, 3.9),
    _gun('glock', 'Glock-18', 200, 30, 0.94, 0.85, 4),
    _gun('mac10', 'MAC-10', 1050, 29, 1.15, 0.8, 4, award: 600),
  ],
  'items': {
    'flashbang': 200,
    'smokegrenade': 300,
    'hegrenade': 300,
    'kevlar': 650,
    'helmet': 1000,
  },
  'cash': {
    'team_loser_bonus': 1400,
    'team_loser_bonus_consecutive_rounds': 500,
    'team_terrorist_win_bomb': 3500,
    'team_win_by_defusing_bomb': 3500,
    'team_elimination_bomb_map': 3250,
    'team_win_by_time_running_out_bomb': 3250,
    'team_planted_bomb_but_defused': 600,
  },
};

/// One row of /api/lineups: thrown from [pos] onto [land].
Map<String, dynamic> lineupJson(
  String id,
  List<num> pos,
  List<num> land, {
  String nade = 'smokegrenade',
  String name = 'Window Smoke From T Spawn',
  String how = 'jumpthrow',
  int thrown = 0,
  bool posLower = false,
  bool landLower = false,
}) => {
  'id': id,
  'nade': nade,
  'side': 'T',
  'name': name,
  'how': how,
  'thrown': thrown,
  'pos': pos,
  'land': land,
  'pos_lower': posLower,
  'land_lower': landLower,
};

/// /api/lineups: four smokes and a flash on Mirage, one smoke on Nuke.
Map<String, dynamic> lineupsJson() => {
  'maps': {
    'de_nuke': [
      lineupJson(
        'n1',
        [500, 500],
        [600, 600],
        name: 'Ramp Smoke',
        posLower: true,
      ),
    ],
    'de_mirage': [
      lineupJson('m1', [900, 300], [450, 500], thrown: 9),
      lineupJson(
        'm2',
        [700, 500],
        [455, 505],
        name: 'Window Smoke From Mid',
        how: 'stand still, left click',
      ),
      lineupJson('m3', [300, 200], [200, 800], name: 'Van Smoke'),
      lineupJson('m4', [600, 900], [100, 100], name: 'CT Smoke'),
      lineupJson(
        'f1',
        [800, 550],
        [690, 650],
        nade: 'flashbang',
        name: 'Ramp Flash From T Ramp',
        how: 'crouch, throw',
        landLower: true,
      ),
    ],
  },
};
