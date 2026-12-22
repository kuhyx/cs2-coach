/// drills/drills.json with its drills, for the browser version, which has no
/// coach to ask. test/site/plan_data_test.dart keeps it equal to drills/.
library;

import 'package:cs2_coach/site/plan_data_1.dart';
import 'package:cs2_coach/site/plan_data_2.dart';
import 'package:cs2_coach/site/plan_data_3.dart';

/// The plan as JSON.
const String planJson = planPart1 + planPart2 + planPart3;
