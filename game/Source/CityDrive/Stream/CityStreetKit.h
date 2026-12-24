// The meshes that stand for the things in a tile's tree list (tools/citystream/street_things.h writes them): trees, lamps, street furniture, wear.
#pragma once

#include "CoreMinimal.h"

namespace CityStreet
{
	enum ESeason : uint8 { Any, Winter, Leafy, Spring, Summer };   // Leafy: spring and summer

	struct FThing
	{
		const TCHAR* Path;
		uint8 Kind;        // as in streetgen::Thing
		bool bFar;         // stands as far as the houses; else only as far as the facade pieces
		float Draw;        // metres it is drawn to
		bool bShadow;
		ESeason Season;
		float Down;        // centimetres below the pavement: 13 lies on the carriageway
		uint8 Variant = 0; // trees: which of the shapes below stands on this spot, 0 for all other things
		float From = 0;    // metres from which it is drawn; Draw is where the next coarser one takes over
		uint8 Of = 0;      // plants: how many shapes there are, so that Variant 1 to Of share the spots; 0 for trees
		bool bMore = false; // a coarser one takes over at Draw, so there is no fading
	};

	// The three distances of a street tree. Beyond kMidMetres a tree casts no shadow. The last one ends where City.Stream.TreeMetres says.
	constexpr float kMidMetres = 45, kFarMetres = 130;

	inline bool Stands(ESeason Season, const FString& Now)
	{
		const bool bBare = Now == TEXT("winter") || Now == TEXT("autumn"), bSpring = Now == TEXT("spring");
		return Season == Any || (Season == Winter ? bBare : Season == Leafy ? !bBare : Season == Spring ? bSpring : !bBare && !bSpring);
	}

	/** Which tree stands on a spot. The map only says "linden" (0) or "plane" (1). A block of 512 m keeps to one kind, as streets do,
	    one tree in fourteen is a young one put in for a dead one, and neighbours differ in shape. X and Y are centimetres inside the tile. */
	inline uint8 VariantOf(uint8 Kind, int32 TileX, int32 TileY, float X, float Y)
	{
		const uint32 One = HashCombineFast(::GetTypeHash(FMath::RoundToInt32(X)), ::GetTypeHash(FMath::RoundToInt32(Y))) * 2654435761u >> 8;
		if (Kind == 1) return 12 + One % 3;
		if (One / 7 % 14 == 0) return 10 + One % 2;                                    // young
		const uint32 Block = HashCombineFast(::GetTypeHash(TileX >> 1), ::GetTypeHash(TileY >> 1)) * 2654435761u >> 8;
		switch (Block % 16)
		{
		case 0: case 1: case 2: case 3: return 4 + One % 2;                            // pagoda tree
		case 4: case 5: case 6: return 6 + One % 2;                                    // horse chestnut
		case 7: return 8 + One % 2;                                                    // poplar
		default: return 1 + One % 3;                                                   // lime
		}
	}

#define TREE_ONE(Kind, Stem, Name, Shape, Variant, Low, Cap, When) \
	{TEXT("/Game/CityDrive/street4_tree_" Stem "_" Low "/Tree_" Name "_" Cap "_" Shape ".Tree_" Name "_" Cap "_" Shape), Kind, true, kMidMetres, true, When, 0, Variant, 0}, \
	{TEXT("/Game/CityDrive/street4_tree_" Stem "_" Low "/Tree_" Name "_" Cap "_" Shape "_Mid.Tree_" Name "_" Cap "_" Shape "_Mid"), Kind, true, kFarMetres, true, When, 0, Variant, kMidMetres}, \
	{TEXT("/Game/CityDrive/street4_tree_" Stem "_" Low "/Tree_" Name "_" Cap "_" Shape "_Far.Tree_" Name "_" Cap "_" Shape "_Far"), Kind, true, 700, false, When, 0, Variant, kFarMetres}
#define TREE(Kind, Stem, Name, Shape, Variant) TREE_ONE(Kind, Stem, Name, Shape, Variant, "winter", "Winter", Winter), \
	TREE_ONE(Kind, Stem, Name, Shape, Variant, "spring", "Spring", Spring), TREE_ONE(Kind, Stem, Name, Shape, Variant, "summer", "Summer", Summer)
	/** Plants: the shapes of one sort take turns by the place. */
	inline uint8 ShapeOf(float X, float Y, uint8 Of) { return 1 + (HashCombineFast(::GetTypeHash(FMath::RoundToInt32(X)), ::GetTypeHash(FMath::RoundToInt32(Y))) * 2654435761u >> 12) % Of; }
#define PLANT_MESH(Stem, When, Shape) TEXT("/Game/CityDrive/" Stem "/" Stem "_" When "_" Shape "." Stem "_" When "_" Shape)
#define PLANT_2(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, When, Season) \
	{PLANT_MESH(Stem, When, Shape), Kind, false, Near, bShade, Season, 0, Variant, 0, Of, true}, {PLANT_MESH(Stem, When, Shape "_Mid"), Kind, false, Mid, false, Season, 0, Variant, Near, Of, false}
#define PLANT_3(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, Far, When, Season) \
	{PLANT_MESH(Stem, When, Shape), Kind, false, Near, bShade, Season, 0, Variant, 0, Of, true}, {PLANT_MESH(Stem, When, Shape "_Mid"), Kind, false, Mid, bShade, Season, 0, Variant, Near, Of, true}, \
	{PLANT_MESH(Stem, When, Shape "_Far"), Kind, false, Far, false, Season, 0, Variant, Mid, Of, false}
#define PLANT2(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid) PLANT_2(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, "winter", Winter), \
	PLANT_2(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, "spring", Spring), PLANT_2(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, "summer", Summer)
#define PLANT3(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, Far) PLANT_3(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, Far, "winter", Winter), \
	PLANT_3(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, Far, "spring", Spring), PLANT_3(Kind, Stem, Shape, Variant, Of, bShade, Near, Mid, Far, "summer", Summer)
#define THING(Stem, Mesh) TEXT("/Game/CityDrive/" Stem "/" Mesh "." Mesh)
	static const FThing kThings[] = {
		TREE(0, "lime", "Lime", "A", 1),
		TREE(0, "lime", "Lime", "B", 2),
		TREE(0, "lime", "Lime", "C", 3),
		TREE(0, "pagoda", "Pagoda", "A", 4),
		TREE(0, "pagoda", "Pagoda", "B", 5),
		TREE(0, "chestnut", "Chestnut", "A", 6),
		TREE(0, "chestnut", "Chestnut", "B", 7),
		TREE(0, "poplar", "Poplar", "A", 8),
		TREE(0, "poplar", "Poplar", "B", 9),
		TREE(0, "young", "Young", "A", 10),
		TREE(0, "young", "Young", "B", 11),
		TREE(1, "plane", "Plane", "A", 12),
		TREE(1, "plane", "Plane", "B", 13),
		TREE(1, "plane", "Plane", "C", 14),
		{THING("street2_lamp_single_arm", "Street_Lamp_Single"), 2, true, 0, true, Any, 0},
		{THING("street2_lamp_single_arm", "Lamp_Lens"), 2, true, 0, true, Any, 0},
		{THING("street_bollard", "Bollard"), 3, false, 120, true, Any, 0},
		{THING("street2_ball_bollard", "Ball_Bollard"), 4, false, 100, true, Any, 0},
		{THING("street3_slim_post", "Slim_Post"), 5, false, 100, true, Any, 0},
		{THING("street2_bin_framed", "Bin_Framed"), 6, false, 140, true, Any, 0},
		{THING("street_bin", "Litter_Bin"), 7, false, 140, true, Any, 0},
		{THING("street_bench", "Bench"), 8, false, 150, true, Any, 0},
		{THING("street3_cabinet_a", "Power_Cabinet_A"), 9, false, 160, true, Any, 0},
		{THING("street3_cabinet_b", "Power_Cabinet_B"), 10, false, 160, true, Any, 0},
		{THING("street_utility_cabinet", "Utility_Cabinet"), 11, false, 160, true, Any, 0},
		{THING("street2_waste_container", "Waste_Container"), 12, false, 180, true, Any, 0},
		{THING("street3_waste_bags", "Waste_Bags"), 13, false, 110, true, Any, 0},
		{THING("street2_waste_bell_yellow", "Waste_Bell_Yellow"), 14, false, 180, true, Any, 0},
		{THING("street2_bike_hoop", "Bike_Hoop"), 15, false, 90, false, Any, 0},
		{THING("street3_bicycle_black", "Bicycle"), 16, false, 130, true, Any, 0},
		{THING("street3_bicycle_red", "Bicycle"), 17, false, 130, true, Any, 0},
		{THING("street3_kick_scooter", "Kick_Scooter"), 18, false, 110, true, Any, 0},
		{THING("street3_litter_a", "Litter"), 19, false, 55, false, Any, 0},
		{THING("street3_litter_b", "Litter"), 20, false, 55, false, Any, 0},
		{THING("street3_leaves_kerb_a", "Leaves_Kerb"), 21, false, 70, false, Winter, 12},
		{THING("street3_leaves_kerb_b", "Leaves_Kerb"), 22, false, 70, false, Winter, 12},
		{THING("street3_patch_a", "Pavement_Patch"), 23, false, 90, false, Any, 0},
		{THING("street3_patch_b", "Pavement_Patch"), 24, false, 90, false, Any, 0},
		{THING("street3_patch_c", "Pavement_Patch"), 25, false, 90, false, Any, 0},
		{THING("street2_manhole_road", "Manhole_Road"), 26, false, 100, false, Any, 12.3f},
		{THING("street2_drain_cover", "Drain_Cover"), 27, false, 80, false, Any, 12.3f},
		{THING("street2_manhole_pavement", "Manhole_Pavement"), 28, false, 70, false, Any, 0},
		{THING("street3_planter_shrub", "Planter_Shrub"), 29, false, 150, true, Any, 0},
		{THING("street2_low_planter", "Low_Planter"), 30, false, 150, true, Any, 0},
		{THING("street2_bus_stop_post", "Bus_Stop_Post"), 31, false, 200, true, Any, 0},
		{THING("street_bus_shelter", "Bus_Shelter"), 32, false, 300, true, Any, 0},
		{THING("street_bus_shelter", "Shelter_Glass"), 32, false, 300, false, Any, 0},
		{THING("street_advertising_column", "Advertising_Column"), 33, false, 250, true, Any, 0},
		{THING("street3_pole_box", "Pole_Box"), 34, false, 200, true, Any, 0},
		{THING("street2_trolley_pole_plain", "Trolley_Pole"), 35, true, 500, true, Any, 0},
		{THING("street3_hedge", "Hedge"), 36, false, 140, true, Any, 0},
		{THING("street3_fence", "Low_Fence"), 37, false, 130, false, Any, 0},
		{THING("street3_wall", "Low_Wall"), 38, false, 250, true, Any, 0},
		// what grows below the trees, and things of use (tools/citystream/places.h, kinds 80 to 116)
		PLANT2(80, "grass_short", "a", 1, 4, false, 11, 38),
		PLANT2(80, "grass_short", "b", 2, 4, false, 11, 38),
		PLANT2(80, "grass_short", "c", 3, 4, false, 11, 38),
		PLANT2(80, "grass_short", "d", 4, 4, false, 11, 38),
		PLANT2(81, "grass_long", "a", 1, 4, false, 14, 50),
		PLANT2(81, "grass_long", "b", 2, 4, false, 14, 50),
		PLANT2(81, "grass_long", "c", 3, 4, false, 14, 50),
		PLANT2(81, "grass_long", "d", 4, 4, false, 14, 50),
		PLANT2(82, "weeds_gutter", "a", 1, 4, false, 9, 30),
		PLANT2(82, "weeds_gutter", "b", 2, 4, false, 9, 30),
		PLANT2(82, "weeds_gutter", "c", 3, 4, false, 9, 30),
		PLANT2(82, "weeds_gutter", "d", 4, 4, false, 9, 30),
		PLANT2(83, "weeds_joint", "a", 1, 3, false, 8, 24),
		PLANT2(83, "weeds_joint", "b", 2, 3, false, 8, 24),
		PLANT2(83, "weeds_joint", "c", 3, 3, false, 8, 24),
		PLANT2(84, "weeds_wall", "a", 1, 4, false, 13, 45),
		PLANT2(84, "weeds_wall", "b", 2, 4, false, 13, 45),
		PLANT2(84, "weeds_wall", "c", 3, 4, false, 13, 45),
		PLANT2(84, "weeds_wall", "d", 4, 4, false, 13, 45),
		PLANT3(85, "hedge_a", "a", 1, 3, true, 16, 50, 140),
		PLANT3(85, "hedge_a", "b", 2, 3, true, 16, 50, 140),
		PLANT3(85, "hedge_a", "c", 3, 3, true, 16, 50, 140),
		PLANT3(86, "hedge_b", "a", 1, 3, true, 16, 50, 140),
		PLANT3(86, "hedge_b", "b", 2, 3, true, 16, 50, 140),
		PLANT3(86, "hedge_b", "c", 3, 3, true, 16, 50, 140),
		PLANT3(87, "bush_lilac", "a", 1, 3, true, 18, 55, 160),
		PLANT3(87, "bush_lilac", "b", 2, 3, true, 18, 55, 160),
		PLANT3(87, "bush_lilac", "c", 3, 3, true, 18, 55, 160),
		PLANT3(88, "bush_forsythia", "a", 1, 3, true, 18, 55, 150),
		PLANT3(88, "bush_forsythia", "b", 2, 3, true, 18, 55, 150),
		PLANT3(88, "bush_forsythia", "c", 3, 3, true, 18, 55, 150),
		PLANT2(89, "bush_rose", "a", 1, 3, true, 14, 60),
		PLANT2(89, "bush_rose", "b", 2, 3, true, 14, 60),
		PLANT2(89, "bush_rose", "c", 3, 3, true, 14, 60),
		PLANT3(90, "bush_spiraea", "a", 1, 3, true, 16, 50, 120),
		PLANT3(90, "bush_spiraea", "b", 2, 3, true, 16, 50, 120),
		PLANT3(90, "bush_spiraea", "c", 3, 3, true, 16, 50, 120),
		PLANT2(91, "bed_flowers", "a", 1, 3, false, 14, 60),
		PLANT2(91, "bed_flowers", "b", 2, 3, false, 14, 60),
		PLANT2(91, "bed_flowers", "c", 3, 3, false, 14, 60),
		PLANT3(92, "ivy_wall", "a", 1, 3, true, 16, 50, 140),
		PLANT3(92, "ivy_wall", "b", 2, 3, true, 16, 50, 140),
		PLANT3(92, "ivy_wall", "c", 3, 3, true, 16, 50, 140),
		PLANT3(93, "ivy_fence", "a", 1, 2, true, 15, 50, 120),
		PLANT3(93, "ivy_fence", "b", 2, 2, true, 15, 50, 120),
		PLANT2(94, "planter_tired", "a", 1, 3, true, 15, 70),
		PLANT2(94, "planter_tired", "b", 2, 3, true, 15, 70),
		PLANT2(94, "planter_tired", "c", 3, 3, true, 15, 70),
		PLANT2(95, "balcony_plants", "a", 1, 4, false, 22, 80),
		PLANT2(95, "balcony_plants", "b", 2, 4, false, 22, 80),
		PLANT2(95, "balcony_plants", "c", 3, 4, false, 22, 80),
		PLANT2(95, "balcony_plants", "d", 4, 4, false, 22, 80),
		PLANT2(96, "tree_pit", "a", 1, 3, false, 14, 55),
		PLANT2(96, "tree_pit", "b", 2, 3, false, 14, 55),
		PLANT2(96, "tree_pit", "c", 3, 3, false, 14, 55),
		{THING("street3_fence", "Low_Fence"), 97, false, 110, false, Any, 0},
		{THING("street3_bollard_leaning", "Bollard_Leaning"), 98, false, 100, true, Any, 0},
		{THING("street3_slim_post_leaning", "Slim_Post_Leaning"), 99, false, 100, true, Any, 0},
		{THING("street3_waste_bags", "Waste_Bags"), 100, false, 110, true, Any, 0},
		{THING("places_cardboard", "Places_Cardboard"), 101, false, 90, true, Any, 0},
		{THING("places_sand_heap", "Places_Sand_Heap"), 102, false, 130, true, Any, 0},
		{THING("places_scaffold", "Places_Scaffold"), 103, false, 280, true, Any, 0},
		{THING("places_barrier", "Places_Barrier"), 104, false, 180, true, Any, 0},
		{THING("places_cafe_table", "Places_Cafe_Table"), 105, false, 130, true, Any, 0},
		{THING("places_cafe_umbrella", "Places_Cafe_Umbrella"), 106, false, 220, true, Any, 0},
		{THING("places_market_stand", "Places_Market_Stand"), 107, false, 240, true, Any, 0},
		{THING("street_newspaper_kiosk", "Kiosk_Glass_L"), 108, false, 220, false, Any, 0},
		{THING("street_newspaper_kiosk", "Kiosk_Glass_R"), 108, false, 220, false, Any, 0},
		{THING("street_newspaper_kiosk", "Newspaper_Kiosk"), 108, false, 220, true, Any, 0},
		{THING("street2_flower_kiosk", "Flower_Kiosk_Glass"), 109, false, 220, false, Any, 0},
		{THING("street2_flower_kiosk", "Flower_Kiosk_Light"), 109, false, 220, false, Any, 0},
		{THING("street2_flower_kiosk", "Flower_Kiosk"), 109, false, 220, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Body"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Indicator_L"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Indicator_R"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Lights_Brake"), 115, false, 130, false, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Lights_Head"), 115, false, 130, false, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Lights_Tail"), 115, false, 130, false, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Steering"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Wheel_F"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Scooter_Wheel_R"), 115, false, 130, true, Any, 0},
		{THING("street2_delivery_scooter", "Delivery_Scooter"), 115, false, 130, true, Any, 0},
		{THING("street3_patch_a", "Pavement_Patch"), 110, false, 60, false, Any, 0},
		{THING("street3_patch_b", "Pavement_Patch"), 111, false, 60, false, Any, 0},
		{THING("street3_patch_c", "Pavement_Patch"), 112, false, 60, false, Any, 0},
		{THING("street3_patch_b", "Pavement_Patch"), 113, false, 60, false, Any, 0.4},
		{THING("street3_litter_b", "Litter"), 114, false, 45, false, Any, 0},
		{THING("street3_pigeons_a", "Pigeons"), 116, false, 90, false, Any, 0},
	};
#undef THING
#undef PLANT_MESH
#undef PLANT_2
#undef PLANT_3
#undef PLANT2
#undef PLANT3
#undef TREE
#undef TREE_ONE
}
