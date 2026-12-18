// A small coach state, shaped like /api/app/state.
Map<String, dynamic> drillJson(
  String id, {
  bool daily = true,
  num target = 10,
  bool higher = false,
  String score = 'log',
}) => {
  'id': id,
  'name': 'Drill $id',
  'how': 'how $id',
  'where': 'where $id',
  'minutes': 10,
  'daily': daily,
  'gate': 'gate $id',
  'metric': 'm',
  'target': target,
  'higher': higher,
  'score': score,
};

Map<String, dynamic> stateJson({
  Map<String, dynamic>? active,
  List<Map<String, dynamic>>? reviews,
  List<Map<String, dynamic>>? sessions,
  List<Map<String, dynamic>>? matches,
  List<Map<String, dynamic>>? inputs,
  String today = '2026-12-16',
}) => {
  'plan': {
    'start_date': '2026-12-15',
    'cycle_weeks': [
      {'name': 'Drill week', 'drills_h': 6, 'games_h': 3, 'review_h': 1},
      {'name': 'Drill week', 'drills_h': 6, 'games_h': 3, 'review_h': 1},
      {'name': 'Game week', 'drills_h': 1.5, 'games_h': 7, 'review_h': 1.5},
    ],
    'phases': [
      {'months': '1-3', 'name': 'Base', 'goal': 'g1', 'target': '9-11k'},
      {'months': '4-12', 'name': 'Push', 'goal': 'g2', 'target': '15k'},
    ],
    'milestones': [
      [0, 9000],
      [3, 11000],
      [12, 15000],
      'bad',
    ],
    'drills': [
      drillJson('strafe'),
      drillJson('dm', target: 20, higher: true, score: 'dm'),
      drillJson('nades', daily: false, score: 'self'),
      drillJson('peeks', daily: false, higher: true, score: 'log'),
    ],
    'pass_streak': 2,
  },
  'sessions':
      sessions ??
      [
        {
          'drill': 'dm',
          'date': '2026-12-15',
          'value': 22,
          'verified': true,
          'map': 'de_mirage',
          '_i': 0,
        },
        {'drill': 'dm', 'date': '2026-12-16', 'value': 25, '_i': 1},
        {'drill': 'strafe', 'date': '2026-12-16', 'value': 30, '_i': 2},
      ],
  'ratings': [
    {'date': '2026-12-15', 'rating': 9100, '_i': 0},
  ],
  'matches':
      matches ??
      [
        {
          '_id': 'm1',
          '_date': '2026-12-15',
          'map': 'de_mirage',
          'rounds': 19,
          'kills': 13,
          'deaths': 11,
          'kd': 1.18,
          'adr': 94.1,
          'hs_pct': 61.5,
          'moving_first_shots_pct': 35.3,
          'death_places': {'A': 1, 'B': 3},
          'flagged_rounds': [
            {
              'round': 2,
              'tick': 12615,
              'place': 'TRamp',
              'why': 'lost opening duel',
              'cmd': 'demo_gototick 12615',
            },
          ],
          'verdict': {
            'summary': 'Mirage, 13-11',
            'good': ['HS'],
            'bad': [
              {'text': 'moving', 'drill': 'strafe'},
            ],
          },
        },
      ],
  'inputs':
      inputs ??
      [
        inputJson('2026-12-15', 20, 40),
        {...inputJson('2026-12-16', 8, 70), 'median_stop_to_shot_ms': null},
      ],
  'targets': {
    'match': {
      'moving_first_shots_pct': {
        'target': 15,
        'higher': false,
        'label': 'Moving first shots',
      },
      'adr': {'target': 80, 'higher': true, 'label': 'ADR'},
      'opening_win_pct': {'target': 50, 'higher': true, 'label': 'Openings'},
    },
    'input': {
      'moving_pct': {'target': 10, 'higher': false, 'label': 'Moving'},
      'counter_of_moving_stops_pct': {
        'target': 60,
        'higher': true,
        'label': 'Counter-strafed',
      },
    },
  },
  'today': today,
  'active': active,
  'reviews': reviews ?? <dynamic>[],
};

Map<String, dynamic> liveJson({
  String stage = 'run',
  bool verified = false,
  bool askScore = false,
  String drill = 'strafe',
  List<int>? block,
}) => {
  'drill': drill,
  if (block != null) 'block': block,
  'started': 1000,
  'date': '2026-12-16',
  'map': 'de_mirage',
  'mode': null,
  'stage': stage,
  'evidence': {
    'elapsed_s': 125,
    'active_min': 2.5,
    'need_min': 8,
    'shots': 40,
    'need_shots': 30,
    'kills': 3,
    'cs2': true,
    'gsi': true,
    'on_map': true,
    'ok_time': false,
    'ok_shots': true,
    'verified': verified,
    'score': 12.5,
    'ask_score': askScore,
  },
};

Map<String, dynamic> reviewJson({
  String id = '1765',
  String status = 'done',
  String? choice,
}) => {
  'id': id,
  'drill': 'strafe',
  'date': '2026-12-16',
  'status': status,
  'video': '/v/$id.mkv',
  'video_s': 600,
  'review': status != 'done'
      ? null
      : {
          'summary': 'Good stops.',
          'right': ['stops'],
          'wrong': ['wide swings'],
          'improve': ['crosshair'],
          'drills': [
            {'drill': 'dm', 'why': 'more reps'},
          ],
          'drill_changes': [
            {
              'id': '$id-0',
              'drill': 'strafe',
              'title': 'Shorter',
              'why': 'tired',
              'change': '8 min',
              'choice': ?choice,
            },
          ],
          'moments': [
            {
              't': 30,
              'title': 'late',
              'text': 'stop sooner',
              'shapes': [
                {'kind': 'circle', 'x': 0.5, 'y': 0.5, 'r': 0.1, 'label': 'x'},
              ],
            },
            {'t': 10, 'title': 'early', 'text': 'ok', 'shapes': <dynamic>[]},
          ],
        },
};

Map<String, dynamic> inputJson(String date, num moving, num counter) => {
  '_id': date,
  '_date': date,
  'first_shots': 30,
  'still_pct': 100 - moving,
  'moving_pct': moving,
  'counter_pct': 0,
  'release_pct': 0,
  'counter_of_moving_stops_pct': counter,
  'median_stop_to_shot_ms': 120,
};
