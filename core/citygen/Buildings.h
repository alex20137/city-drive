// Building rules: from a footprint, its tags and the streets round it to a style, storeys, facade pieces, light-ray boxes and a roof.
// Plain C++20, no engine types, no global state. All chance comes from the OpenStreetMap number, so a house is the same on every drive.
// Metres, x east, y north, outline counter-clockwise. The decisions are those of the tested prototype (cities/buildings_and_streets/assign.py);
// tests/compare.cpp proves it. What the prototype did not decide (variant, colours, wear) is added in look().
#pragma once
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

namespace citygen {

enum class City : uint8_t { Bucharest, Milan };
struct V2 { double x = 0, y = 0; };

// Where a value comes from. Kept with the building so that nothing invented is ever taken for a fact.
enum class Who : uint8_t { Mapped, Inferred, Invented, Survey };

// The tag `building=...`, reduced to what the rules ask for.
enum class Use : uint8_t { Other, Yes, Apartments, Residential, Office, Commercial, Hotel, Industrial, Public, Church, Small };
Use useOf(const char* tag);

enum class Style : uint8_t { Special, Small, Mod, Neo, Ecl, Pan, Out, New, Glass, Pub, Lib, L19, Con, Rin, Ind, Tow, Count };
const char* name(Style);
uint8_t bodyStyle(Style);        // the numbers of city1/FORMAT.md, 0 to 15

// Families of the kit, in the order of kit.py. A mesh is a family and a variant: "<family>_<a, b, c...>".
enum class Part : uint8_t {
  b_mod_win, b_mod_ribbon, b_mod_loggia, b_mod_round, b_neo_win, b_neo_arch, b_neo_porch, b_ecl_win, b_ecl_corner, b_pan_win, b_pan_loggia, b_pan_stair,
  b_out_win, b_out_porch, m_lib_win, m_lib_balc, m_l19_win, m_con_win, m_con_loggia, m_rin_win, m_rin_gal, m_ind_win, m_ind_gate, x_glass, x_tow_balc,
  x_new_win, x_new_balc, x_public, x_shop, x_shop_shut, x_shop_empty, x_ground_win, x_door, x_gate, x_garage, x_pier, x_blind, x_quoin, x_balc_iron,
  x_balc_plain, x_balc_solid, x_bay_window, x_canopy, x_sign, x_ac, x_dish, x_downpipe, x_cables, x_laundry, x_cornice_rich, x_cornice_plain, x_parapet,
  x_eaves, x_dormer, x_skylight, x_chimney, x_turret, x_vent, x_hut, x_aerial, x_billboard, x_fence, x_yard_wall, x_shed, x_foot, x_gas,
#define BU(name, kinds, triangles, w, h) name,
#include "BucharestParts.inl"
#undef BU
  x_cu_gas, x_cu_power, x_cu_bells, x_cu_paper, x_cu_number, x_cu_wires, x_cu_pipe, x_cu_flue, x_cu_vent, x_cu_sill, x_cu_door, x_cu_lamp, x_cu_bracket,
  Count
};
struct PartInfo { const char* name; int variants, triangles; double w, h; };
const PartInfo& info(Part);

// The families Bucharest's houses are made of, each with parts of its own. None: Milan, churches, sheds, and the test against the prototype.
enum class Fam : uint8_t { None, Mag, Ibl, Neo, Ecl, Cot, Wag, Fif, Six, Pan, Uni, Bou, Ins, Inf, Gla, Yrd, Red, Vl0, Count };
Fam famOf(const char* name);     // "mag", "ibl", ...; Count if unknown
const char* name(Fam);
// What a street is known for, from the street profiles: shares of the families (only used for houses that can be of that family) and up to eight wall colours.
struct StreetLook { float share[size_t(Fam::Count)] = {}; float shops = 0; int colours = 0; uint32_t colour[8] = {}; };

// What is known of the street front of one single house, counted and measured on photos (data/fronts/<city>.txt). It beats every rule; whatever is left out stays with the rules.
struct FrontPlan { Fam fam = Fam::None; int storeys = 0, back = -1; float ground = 0, storey = 0; uint32_t wall = 0; std::vector<float> at; std::vector<std::string> rows; };   // at: middle of each window column as a share of the front, from the left seen from the street; rows: ground storey first, a letter for each column as in Bucharest.inl, S shop, D door, G gate; a row with another number of letters is shared out evenly

struct Road { std::vector<V2> p; int cls = 0; double width = 6.8; uint32_t street = 0; };      // cls 0 small street .. 3 main street; width of the carriageway; street: number made from its name, 0 without one

enum class Side : uint8_t { Rear, Side, Front, Party };
struct Edge { V2 a, b, u, n; double L = 0, d = 1e9; Side kind = Side::Rear; int nb = -1, road = -1; };   // u along the wall, n out of it, d to the road's middle line
struct Line { Side kind = Side::Rear; int nb = -1, road = -1; V2 u; std::vector<int> seg; double L = 0, d = 1e9, nbTop = -1, gap = 99; int cls = 0; double arc = 0; V2 corner; };  // arc: size of a rounded or cut corner, corner: where the walls would meet; nbTop: height of the neighbour touched; gap: wall to carriageway

struct Building {
  int64_t id = 0;
  std::vector<V2> p;
  Use use = Use::Yes;
  int levels = 0;                 // as mapped, 0 = not mapped (a mapped height is turned into storeys by levelsFromHeight)
  double year = 0;                // 0 = not mapped
  bool heritage = false, historic = false;
  bool fromHeight = false;        // levels were worked out from a mapped height
  Style given = Style::Count;     // set from the districts' files: beats the rules; Count = leave it to the rules
  uint32_t paint = 0; int wearSet = -1, redoneSet = -1, shopHabit = -1, roofKind = -1;   // from the street profiles: wall colour 0xRRGGBB, wear 0..255, insulated and repainted, shops on the ground floor, 1 tiles 2 sheet metal; 0 or -1 = leave it to the rules
  bool poor = false, risky = false;   // building:condition bad, or in a seismic risk class
  // worked out by analyse()
  double area = 0, per = 0, len = 0, wid = 0, party = 0, front = 0, ring = 0, set = 99, top0 = 3;
  V2 c;
  int road = -1, shops = 0, lv = 0, tint = 0;
  double fh = 1, fg = 1, fb = 1; int spin = 0;      // this house's own share of the usual storey, ground floor and bay; spin: moves its choices away from those of a neighbour it touches
  Who whoLevels = Who::Mapped, whoStyle = Who::Inferred;
  Style style = Style::Special;
  Fam fam = Fam::None;            // Bucharest's own family; set it before analyse() to beat the rules (a surveyed house)
  bool own = false;               // decided by the rules for Bucharest (Bucharest.inl), not by those of the prototype
  bool yard = false;              // has a courtyard: its roof is cut by the caller, so no set-back storeys
  uint32_t street = 0; const StreetLook* look = nullptr; const FrontPlan* plan = nullptr;      // the street of its widest front on the largest street
  std::vector<Edge> e;
  std::vector<Line> f;
};
int levelsFromHeight(double metres);

struct Town { City city = City::Bucharest; V2 centre; std::vector<Building> b; std::vector<Road> roads; std::vector<V2> shops; std::unordered_map<uint32_t, StreetLook> looks; std::unordered_map<int64_t, FrontPlan> plans; };

struct Options { bool asPrototype = false; };      // true: exactly the prototype's decisions and list, for the test
void analyse(Town&, Options = {});                 // edges, streets, storeys and styles of every building
Style style(City, const Building&, Options = {});  // uses id, use, year, lv, area, len, wid, party, front, road, set, ring, heritage

// The four free values that go with every piece to the material.
struct Look {
  uint32_t wall = 0;       // 0xRRGGBB, sRGB: the colour of this house's wall
  uint8_t wear = 0;        // 0 fresh .. 255 falling apart
  uint8_t surface = 0;     // 0 smooth render, 1 coarse render, 2 panel concrete, 3 clinker, 4 small mosaic tiles, 5 stone slabs
  uint8_t frame = 0;       // 0 white plastic, 1 white old wood, 2 brown wood, 3 dark metal, 4 grey aluminium, 5 oxide red steel
  uint8_t shutter = 0;     // index into the shutter colours: 0 green, 1 brown, 2 grey, 3 cream, 4 white, 5 dark green
  uint8_t trim = 0;        // sills, frames, cornices: 0 the wall's own render, a little lighter; 1 pale stone; 2 bare concrete; 3 white paint; 4..11 the accent paints of insulated blocks
  uint8_t base = 0;        // plinth and shop piers: 0 cement render; 1 pale limestone; 2 polished dark granite; 3 grey-brown granite; 4 travertine
  uint8_t room = 0;        // painted room or shop behind the glass, curtain
  uint8_t lit = 0;         // at night: 0 dark, else brightness and warmth
  uint8_t seed = 0;        // free chance for the material
};
struct Piece {
  Part part = Part::x_pier; uint8_t variant = 0; uint16_t line = 0;
  double x = 0, y = 0, z = 0, yaw = 0;             // yaw: anticlockwise from east, the piece's u axis; it looks to the right of that axis (out of the wall)
  double scaleU = 1, scaleZ = 1;
  Look look;
};
struct Box { double x = 0, y = 0, z = 0, yaw = 0, length = 0, depth = 0, height = 0; uint32_t wall = 0; bool roof = false; };   // x, y, z: middle of the bottom edge on the wall's outer face
struct Roof { std::vector<double> v; std::vector<uint32_t> i; std::vector<uint8_t> kind; };   // x y z triples; kind per triangle: 0 flat felt, 1 clay tiles, 2 sheet metal

double height(City, const Building&);
struct Upright { V2 a, b; double base = 0, top = 0; bool blank = false; uint16_t line = 0; };
bool fence(const Building&, size_t line, double& out);                       // Bucharest: does this front have a garden fence of its own, and how far before the wall
void walls(City, const Building&, std::vector<Upright>&);                    // the plain walls behind the pieces, set-back storeys apart
void pieces(City, const Building&, std::vector<Piece>&, Options = {});
void boxes(City, const Building&, std::vector<Box>&);                        // thin walls for light rays, 0.3 m behind the front, set back at loggias
void roof(City, const Building&, Roof&);

// What the loading part draws from afar (city1/FORMAT.md, section 2): the same decisions as numbers.
struct Body { uint8_t levels = 1, style = 0, tint = 0, wear = 0; float ground = 3.6f, storey = 3.1f, bay = 3.f, plinth = .6f; Who whoLevels = Who::Inferred, whoStyle = Who::Inferred; uint32_t wall = 0; };
Body body(City, const Building&);

}  // namespace citygen
