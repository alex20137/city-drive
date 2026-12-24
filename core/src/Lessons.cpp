#include "citydrive/Lessons.h"

#include <cstring>

namespace citydrive {

namespace {
constexpr Lesson kLessons[] = {
    {"bucuresti", "b1", "Straight up the boulevard",
     "Magheru to Lascăr Catargiu. Four painted lanes, then none. Hold your line across.", 20, -164, 111, -191, 141, 1},
    {"bucuresti", "b2", "Down from Catargiu",
     "Catargiu to Magheru, straight over the crossed markings.", -190, 122, 324, -25, -83, 2},
    {"bucuresti", "b3", "Dacia, west to east",
     "Across both boulevard streams. The ghost arrows do not help. Your signal does.", -185, 14, 10, 87, 29, 3},
    {"bucuresti", "b4", "Around the crescent",
     "Dacia, east to west, the long way round the island. Five lanes split into six.", 130, 40, 180, -180, 15, 3},
    {"bucuresti", "b5", "Magheru to Dorobanți side",
     "Right off the boulevard at the slip lane, then join Dacia.", 20, -164, 111, 100, 29, 4},
    {"bucuresti", "b7", "The right lane that runs out",
     "From Dacia west, turn right down Magheru. Three lanes turn, and the dashes push the inside one at oncoming traffic.", -185, 14, 10, -25, -83, 1},
    {"bucuresti", "b6", "The left arrow with no left",
     "From Dacia west, turn left to go north up Catargiu. The arrow comes one road too early: cross the first side, then turn.", -185, 14, 10, -191, 141, 1},
    {"milano", "m1", "Round the outside",
     "Viale Filippetti to Viale Caldara. The easy side of the square: asphalt, two lanes, one signal.", -200, 14, 0, -25, 195, 1},
    {"milano", "m2", "Onto the stone",
     "Viale Monte Nero into Viale Sabotino. Your lane lines end, and the tram shares the square with you.", 36, 172, 249, -28, -50, 2},
    {"milano", "m3", "Corso Lodi through the square",
     "Arrive on Corso Lodi, cross the stone, leave by Viale Caldara. This is the junction people avoid.", 150, -121, 140, -25, 195, 3},
    {"milano", "m4", "The Corso",
     "Up from Viale Sabotino, through the square, then down Corso di Porta Romana: rails, parked cars on both sides, and the traffic zone.", -112, -91, 14, -230, 213, 3},
    {"milano", "m5", "Side streets",
     "Via Botta, Muratori, Vasari and Lattuada: narrow one-way streets, where the car from the right goes first.", 112, 126, 242, 150, 162, 2},
    {"milano", "m6", "Out to the south",
     "Viale Caldara, round the gate, then away down Corso Lodi.", -30, 205, 260, 200, -165, 4},
};
constexpr Place kPlaces[] = {
    {"bucuresti", "Bulevardul Magheru", "Down from the square", -36, -51},
    {"bucuresti", "Bulevardul Lascăr Catargiu", "North side", -145, 90},
    {"bucuresti", "Bulevardul Dacia", "East, towards Dorobanți", 127, 30},
    {"bucuresti", "Bulevardul Dacia", "West side", -237, 4},
    {"bucuresti", "Piața Alexandru Lahovari", "Around the small square", 193, -142},
    {"bucuresti", "Calea Dorobanților", "South end", 165, -35},
    {"bucuresti", "Strada George Enescu", "Side street", 82, -266},
    {"bucuresti", "Strada Biserica Amzei", "Old centre", -137, -133},
    {"bucuresti", "Strada Mendeleev", "Old centre", -78, -219},
    {"bucuresti", "Strada Tache Ionescu", "Old centre", -12, -260},
    {"bucuresti", "Strada Visarion", "Behind the square", -213, 83},
};
constexpr int kCount = static_cast<int>(sizeof(kLessons) / sizeof(kLessons[0]));
}  // namespace

const Lesson* lessons(int& count) {
  count = kCount;
  return kLessons;
}

const Place* places(const char* city, int& count) {
  const Place* first = nullptr;
  count = 0;
  for (const Place& p : kPlaces)
    if (std::strcmp(p.city, city) == 0) { if (!first) first = &p; ++count; }
  return first;
}

const Lesson* findLesson(const char* id) {
  for (const Lesson& l : kLessons)
    if (std::strcmp(l.id, id) == 0) return &l;
  return nullptr;
}

}  // namespace citydrive
