// The driving lessons: where each one starts and ends. Same table as the prototype.
#pragma once

#include "citydrive/Sim.h"

namespace citydrive {

struct Lesson {
  const char* city;   // file name in data/, without .json
  const char* id;
  const char* title;
  const char* about;
  double startX, startY, startHeadingDeg;
  double destX, destY;
  int recommendedLevel;

  SimOptions options(int level, uint32_t seed) const {
    SimOptions o;
    o.start = {startX, startY};
    o.startHeadingDeg = startHeadingDeg;
    o.hasDest = true;
    o.dest = {destX, destY};
    o.level = level;
    o.seed = seed;
    return o;
  }
};

// Where the navigation screen can take the learner. Every place can be reached from every other one, so a drive can always go on.
struct Place {
  const char* city;
  const char* name;
  const char* detail;
  double x, y;
};
const Place* places(const char* city, int& count);  // the places of one city, in a row

const Lesson* lessons(int& count);
const Lesson* findLesson(const char* id);  // null if there is none

}  // namespace citydrive
