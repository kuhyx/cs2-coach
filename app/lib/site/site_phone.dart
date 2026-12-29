/// The browser version's numbers for the drills without CS2: the guns met
/// most, the money rules, and invented lineups on its own practice map.
library;

import 'package:cs2_coach/site/sandbox_map.dart';

/// Each gun's name, price, kill award, damage, armor ratio, falloff and head
/// multiplier.
const Map<String, (String, int, int, double, double, double, double)> _guns = {
  'ak47': ('AK-47', 2700, 300, 36, 1.55, 0.98, 4),
  'm4a1': ('M4A4', 2900, 300, 33, 1.4, 0.97, 4),
  'm4a1_silencer': ('M4A1-S', 2900, 300, 38, 1.4, 0.94, 3.475),
  'awp': ('AWP', 4750, 100, 115, 1.95, 0.99, 4),
  'deagle': ('Desert Eagle', 700, 300, 53, 1.864, 0.85, 3.9),
  'glock': ('Glock-18', 200, 300, 30, 0.94, 0.85, 4),
  'usp_silencer': ('USP-S', 200, 300, 35, 1.01, 0.91, 4),
  'galilar': ('Galil AR', 1800, 300, 30, 1.55, 0.98, 4),
  'famas': ('FAMAS', 1950, 300, 30, 1.4, 0.96, 4),
  'mp9': ('MP9', 1250, 600, 26, 1.2, 0.87, 4),
  'mac10': ('MAC-10', 1050, 600, 29, 1.15, 0.8, 4),
};

/// The body of `/api/gamefacts`.
Map<String, Object> siteFacts() => {
  'guns': [
    for (final MapEntry(
          :key,
          value: (name, price, award, damage, armor, falloff, head),
        )
        in _guns.entries)
      {
        'id': key,
        'name': name,
        'price': price,
        'award': award,
        'damage': damage,
        'armor': armor,
        'falloff': falloff,
        'head': head,
      },
  ],
  'items': const {
    'flashbang': 200,
    'smokegrenade': 300,
    'hegrenade': 300,
    'kevlar': 650,
    'helmet': 1000,
  },
  'cash': const {
    'team_loser_bonus': 1400,
    'team_loser_bonus_consecutive_rounds': 500,
    'team_terrorist_win_bomb': 3500,
    'team_win_by_defusing_bomb': 3500,
    'team_elimination_bomb_map': 3250,
    'team_win_by_time_running_out_bomb': 3250,
    'team_planted_bomb_but_defused': 600,
  },
};

/// The nade, side, place stood at, place landed on and throw of each lineup.
const _lineups = [
  ('smokegrenade', 'T', 'TSpawn', 'Window', 'jumpthrow'),
  ('smokegrenade', 'T', 'Garage', 'CTSpawn', 'jumpthrow'),
  ('smokegrenade', 'T', 'LongHall', 'Balcony', 'stand still, left click'),
  ('smokegrenade', 'T', 'Fountain', 'Market', 'stand still, left click'),
  ('smokegrenade', 'T', 'Tunnels', 'BackB', 'crouch, throw'),
  ('flashbang', 'T', 'LongHall', 'ASite', 'jumpthrow'),
  ('flashbang', 'T', 'Tunnels', 'BSite', 'crouch, throw'),
  ('molotov', 'CT', 'Market', 'Middle', 'stand still, left click'),
  ('hegrenade', 'CT', 'CTSpawn', 'Stairs', 'jumpthrow'),
];

const _nades = {
  'smokegrenade': 'Smoke',
  'flashbang': 'Flash',
  'molotov': 'Molotov',
  'hegrenade': 'HE',
};

/// The body of `/api/lineups`.
Map<String, Object> siteLineups() {
  List<double> at(String place) {
    final (x, y) = centre(place);
    return [x, y];
  }

  return {
    'maps': {
      sandboxMap: [
        for (final (nade, side, from, to, how) in _lineups)
          {
            'id': '$from-$to',
            'nade': nade,
            'side': side,
            'name':
                '${sandboxPlaces[to]!.$1} ${_nades[nade]} '
                'From ${sandboxPlaces[from]!.$1}',
            'how': how,
            'pos': at(from),
            'land': at(to),
          },
      ],
    },
  };
}

/// The practice map's places in Polish.
const sandboxPolish = {
  'TSpawn': 'Spawn T',
  'Yard': 'Podwórze',
  'Tunnels': 'Tunele',
  'BSite': 'Obszar B',
  'BackB': 'Tyły B',
  'Market': 'Targ',
  'Fountain': 'Fontanna',
  'Middle': 'Środek',
  'Window': 'Okno',
  'CTSpawn': 'Spawn CT',
  'LongHall': 'Długi korytarz',
  'Garage': 'Garaż',
  'ASite': 'Obszar A',
  'Stairs': 'Schody',
  'Balcony': 'Balkon',
};
