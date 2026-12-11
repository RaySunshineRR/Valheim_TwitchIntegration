#!/usr/bin/env python3
"""Build Valheim Twitch command store from Heim-Heim prefab-catalog.json."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path(
    "/media/rayray/BigChungus/000_AI_WORKSPACE/ZZ_Heim-Heim/docs/prefab-catalog.json"
)
ECONOMY_CATALOG = Path(
    "/media/rayray/BigChungus/000_AI_WORKSPACE/ZZ_Heim-Heim/docs/heimheim-catalog.json"
)
OUT_JS = ROOT / "js" / "commands-data.js"
ICON_DIR = ROOT / "assets" / "icons"
ICON_MAP = ROOT / "assets" / "icon-map.json"
# prefab → coinCost / command / alias from heimheim-catalog.json (filled in main)
ECONOMY_COMMANDS: dict[str, str] = {}
ECONOMY_ALIASES: dict[str, str] = {}
COIN_COSTS: dict[str, int] = {}
# prefab → defaultAmount (materials → 10); stack display cost = coinCost × amount
DEFAULT_AMOUNTS: dict[str, int] = {}
# prefab → tier int from economy catalog (mead biome overrides)
ECONOMY_TIERS: dict[str, int] = {}
# prefab → catalog category / subcategory (builder SoT — stop re-slop on rebuild)
ECONOMY_CATEGORIES: dict[str, str] = {}
ECONOMY_SUBCATEGORIES: dict[str, str] = {}
PACK_PRICE: set[str] = set()
TIER_LABEL = {
    0: "T0 · Meadows",
    1: "T1 · Black Forest",
    2: "T2 · Swamp",
    3: "T3 · Mountain",
    4: "T4 · Plains",
    5: "T5 · Mistlands",
    6: "T6 · Ashlands",
    7: "T7 · Deep North",
}
WIKI_IMG = "https://valheim.weirdgloop.org/images/"
WIKI_API = "https://valheim.weirdgloop.org/api.php"
UA = {"User-Agent": "ValheimTwitchStore/0.6 (+https://github.com/raysunshinerr/Valheim_TwitchIntegration)"}

BIOME_ORDER = [
    "Meadows",
    "Black Forest",
    "Swamp",
    "Mountain",
    "Plains",
    "Mistlands",
    "Ashlands",
    "Ocean",
    "Deep North",
    "Bosses",
]

# Prefab → wiki image overrides (when heuristics miss)
ICON_OVERRIDES = {
    'AncientSeed': 'Ancient_Seed.png',
    'ArmorAshlandsMediumChest': 'Breastplate_of_Ask.png',
    'ArmorAshlandsMediumlegs': 'Trousers_of_Ask.png',
    'ArmorBronzeChest': 'Bronze_Plate_Tunic.png',
    'ArmorBronzeHelmet': 'Bronze_Helmet.png',
    'ArmorBronzeLegs': 'Bronze_Plate_Leggings.png',
    'ArmorCarapaceChest': 'Carapace_Breastplate.png',
    'ArmorCarapaceLegs': 'Carapace_Greaves.png',
    'ArmorDeepNorthHeavyChest': 'Breastplate_of_the_Protector.png',
    'ArmorDeepNorthHeavylegs': 'Trousers_of_the_Protector.png',
    'ArmorDeepNorthMageChest': 'Robes_of_the_Caller.png',
    'ArmorDeepNorthMagelegs': 'Trousers_of_the_Caller.png',
    'ArmorDeepNorthMediumChest': 'Chestpiece_of_the_Vanguard.png',
    'ArmorDeepNorthMediumlegs': 'Trousers_of_the_Vanguard.png',
    'ArmorDress1': 'Simple_dress_brown.png',
    'ArmorDress10': 'Simple_dress_natural.png',
    'ArmorDress2': 'Shawl_dress_brown.png',
    'ArmorDress3': 'Beaded_dress_brown.png',
    'ArmorDress4': 'Simple_dress_blue.png',
    'ArmorDress5': 'Shawl_dress_blue.png',
    'ArmorDress6': 'Beaded_dress_blue.png',
    'ArmorDress7': 'Simple_dress_yellow.png',
    'ArmorDress8': 'Shawl_dress_yellow.png',
    'ArmorDress9': 'Beaded_dress_yellow.png',
    'ArmorFlametalChest': 'Flametal_Breastplate.png',
    'ArmorFlametalLegs': 'Flametal_Greaves.png',
    'ArmorGoldHeavyChestUncooked': 'Cast_Breastplate_of_the_Protector.png',
    'ArmorGoldHeavyHelmetUncooked': 'Cast_Helmet_of_the_Protector.png',
    'ArmorGoldHeavyLegsUncooked': 'Cast_Trousers_of_the_Protector.png',
    'ArmorGoldMageChestUncooked': 'Cast_Robes_of_the_Caller.png',
    'ArmorGoldMageHelmetUncooked': 'Cast_Headdress_of_the_Caller.png',
    'ArmorGoldMageLegsUncooked': 'Cast_Trousers_of_the_Caller.png',
    'ArmorGoldMediumChestUncooked': 'Cast_Chestpiece_of_the_Vanguard.png',
    'ArmorGoldMediumHelmetUncooked': 'Cast_Hood_of_the_Vanguard.png',
    'ArmorGoldMediumLegsUncooked': 'Cast_Trousers_of_the_Vanguard.png',
    'ArmorHarvester1': 'Harvest_tunic.png',
    'ArmorHarvester2': 'Harvest_dress.png',
    'ArmorIronChest': 'Iron_Scale_Mail.png',
    'ArmorIronHelmet': 'Iron_Helmet.png',
    'ArmorIronLegs': 'Iron_Greaves.png',
    'ArmorLoxChest': 'Lox_Fur_Jacket.png',
    'ArmorLoxLegs': 'Lox_Fur_Trousers.png',
    'ArmorMageChest': 'Eitr-weave_Robe.png',
    'ArmorMageChest_Ashlands': 'Robes_of_Embla.png',
    'ArmorMageLegs': 'Eitr-weave_Trousers.png',
    'ArmorMageLegs_Ashlands': 'Trousers_of_Embla.png',
    'ArmorPaddedCuirass': 'Padded_Cuirass.png',
    'ArmorPaddedGreaves': 'Padded_Greaves.png',
    'ArmorPaddedHelmet': 'Padded_Helmet.png',
    'ArmorTunic1': 'Simple_tunic_blue.png',
    'ArmorTunic10': 'Simple_tunic_natural.png',
    'ArmorTunic2': 'Cape_tunic_blue.png',
    'ArmorTunic3': 'Beaded_tunic_blue.png',
    'ArmorTunic4': 'Simple_tunic_red.png',
    'ArmorTunic5': 'Cape_tunic_red.png',
    'ArmorTunic6': 'Beaded_tunic_red.png',
    'ArmorTunic7': 'Simple_tunic_yellow.png',
    'ArmorTunic8': 'Cape_tunic_yellow.png',
    'ArmorTunic9': 'Beaded_tunic_yellow.png',
    'ArmorWolfChest': 'Wolf_Hide_Chestpiece.png',
    'ArmorWolfLegs': 'Wolf_Hide_Trousers.png',
    'ArrowFire': 'Fire_Arrow.png',
    'ArrowFrost': 'Frost_Arrow.png',
    'ArrowPoison': 'Poison_Arrow.png',
    'AtgeirGold': 'Nord_Atgeir.png',
    'AtgeirGold_BloodLightning': 'Thunderblood_Atgeir.png',
    'AtgeirGold_FrostFire': 'Frostfire_Atgeir.png',
    'AxeGold': 'Nord_Axe.png',
    'AxeGold_BloodLightning': 'Thunderblood_Axe.png',
    'AxeGold_FrostFire': 'Frostfire_Axe.png',
    'BarberKit': 'Barber_Kit.png',
    'BarleyWine': 'Fire_Resistance_Barley_Wine.png',
    'BarleyWineBase': 'Barley_Wine_Base_-_Fire_Resistance.png',
    'BattleaxeGold': 'Nord_Greataxe.png',
    'BattleaxeGold_BloodLightning': 'Thunderblood_Greataxe.png',
    'BattleaxeGold_FrostFire': 'Frostfire_Greataxe.png',
    'BeltStrength': 'Megingjord.png',
    'Bjorn': 'Bear.png',
    'BjornHide': 'Bear_Hide.png',
    'BjornMeat': 'Bear_Meat.png',
    'BjornPaw': 'Bear_Paw.png',
    'Skeleton_Hildir': 'Brenna.png',
    'Writhan': 'Writhan.png',
    'Fenring_Cultist_Hildir': 'Geirrhafa.png',
    'GoblinBrute_Hildir': 'Thungr.png',
    'GoblinShaman_Hildir': 'Zil.png',
    'BogWitchKvastur': 'Kvastur.png',
    'Charred_Melee_Dyrnwyn': 'Lord_Reto.png',
    'FallenWarrior': 'Fallen_Warrior.png',
    'ShadowPerson': 'Shadow.png',
    'ElakingMole': 'Eyeless_One.png',
    'BlobMork': 'Shapeless_Pulp.png',
    'BlobMorkMini': 'Tiny_Pulp.png',
    'BlobFrost': 'Frost_Blob.png',
    'TrollFrost': 'Gammeltroll.png',
    'JotunWitch': 'Hexen.png',
    'JotunWarrior': 'Krigen.png',
    'GoblinDeepNorth': 'Captive_Fuling.png',
    'DvergerDeepNorth': 'Imprisoned_Dvergr.png',
    'FrozenKing': 'Kall_Fimbulbringer.png',
    'Seal_Pup': 'Baby_Seal.png',
    'DvergerAshlands': 'Dvergr_Rogue.png',
    'BonemawSerpent': 'Bonemaw.png',
    'BlobLava': 'Lava_Blob.png',
    'BlobElite': 'Oozer.png',
    'BlobTar': 'Growth.png',
    'Greydwarf_Elite': 'Greydwarf_Brute.png',
    'Skeleton_Poison': 'Rancid_Remains.png',
    'Hatchling': 'Drake.png',
    'StoneGolem': 'Stone_Golem.png',
    'SeekerBrute': 'Seeker_Soldier.png',
    'SeekerBrood': 'Seeker_Brood.png',
    'Dverger': 'Dvergr_Rogue.png',
    'DvergerMage': 'Dvergr_Mage.png',
    'Unbjorn': 'Vile.png',
    'Goblin': 'Fuling.png',
    'GoblinBrute': 'Fuling_Berserker.png',
    'GoblinShaman': 'Fuling_Shaman.png',
    'Charred_Archer': 'Charred_Marksman.png',
    'Charred_Twitcher': 'Charred_Twitcher.png',
    'Charred_Mage': 'Charred_Warlock.png',
    'Charred_Melee': 'Charred_Warrior.png',
    'FallenValkyrie': 'Fallen_Valkyrie.png',
    'Moose_calf': 'Moose_Calf.png',
    'BlackCore': 'Black_Core.png',
    'BloodGoldKey': 'Bloodstone.png',
    'BoltBlackmetal': 'Black_Metal_Bolt.png',
    'BoltBloodGold': 'Bloodgold_Bolt.png',
    'BoltBone': 'Bone_Bolt.png',
    'BoltCarapace': 'Carapace_Bolt.png',
    'BoltCharred': 'Charred_Bolt.png',
    'BoltIron': 'Iron_Bolt.png',
    'Bonemass': 'Bonemass.png',
    'BowGold': 'Nord_Bow.png',
    'BowGold_BloodLightning': 'Thunderblood_Bow.png',
    'BowGold_FrostFire': 'Frostfire_Bow.png',
    'CandleWick': 'Candle_Wick.png',
    'CapeAsh': 'Ashen_cape.png',
    'CapeAsksvin': 'Asksvin_cloak.png',
    'CapeDeepNorth': 'Moose_Hide_Cape.png',
    'CapeDeepNorthMage': 'Cape_of_the_Caller.png',
    'CapeFeather': 'Feather_Cape.png',
    'CapeLox': 'Lox_Cape.png',
    'CapeOdin': 'Cape_of_Oden.png',
    'CapeWolf': 'Wolf_Fur_Cape.png',
    'CookedBjornMeat': 'Cooked_Bear_Meat.png',
    'CookedBoarMeat': 'Cooked_Boar_Meat.png',
    'CookedDeerMeat': 'Cooked_Deer_Meat.png',
    'CookedLoxMeat': 'Cooked_Lox_Meat.png',
    'CookedMeat': 'Cooked_Boar_Meat.png',
    'CrossbowArbalest': 'Arbalest.png',
    'CrossbowGold': 'Nord_Crossbow.png',
    'CrossbowGold_BloodLightning': 'Thunderblood_Crossbow.png',
    'CrossbowGold_FrostFire': 'Frostfire_Crossbow.png',
    'CrossbowRipper': 'Ripper.png',
    'CrossbowRipperBlood': 'Ripper.png',
    'CrossbowRipperLightning': 'Ripper.png',
    'CrossbowRipperNature': 'Ripper.png',
    'CrownJewel': 'Scintillating_Shell.png',
    'CryptKey': 'Swamp_key.png',
    'Demister': 'Wisplight.png',
    'Dragon': 'Moder.png',
    'DragonTear': 'Dragon_Tear.png',
    'DvergerDeepNorth': 'Imprisoned_Dvergr.png',
    'Dverger': 'Dvergr_(race).png',
    'DvergerArbalest': 'Dvergr_Rogue.png',
    'DvergerMage': 'Dvergr_Mage_fire.png',
    'DvergerMageFire': 'Dvergr_Mage_fire.png',
    'DvergerMageIce': 'Dvergr_Mage_ice.png',
    'DvergerMageSupport': 'Dvergr_Mage_support.png',
    'DvergerAshlands': 'Ashlands_Dvergr.png',

    'DvergrKey': 'Dvergr_Extractor.png',
    'DvergrKeyFragment': 'Dvergr_Extractor.png',
    'Eikthyr': 'Eikthyr.png',
    'Fader': 'Fader.png',
    'FeastAshlands_Material': 'Ashlands_Gourmet_Bowl.png',
    'FeastBlackforest_Material': 'Black_Forest_Buffet_Platter.png',
    'FeastDeepNorth_Material': 'Northern_Morning_Fare.png',
    'FeastMeadows_Material': 'Whole_Roasted_Meadow_Boar.png',
    'FeastMistlands_Material': 'Mushrooms_Galore_á_la_Mistlands.png',
    'FeastMountains_Material': "Hearty_Mountain_Logger's_Stew.png",
    'FeastOceans_Material': "Sailor's_Bounty.png",
    'FeastPlains_Material': 'Plains_Pie_Picnic.png',
    'FeastSwamps_Material': "Swamp_Dweller's_Delight.png",
    'FireworksRocket_Blue': 'Blue_firework.png',
    'FireworksRocket_Cyan': 'Cyan_firework.png',
    'FireworksRocket_Green': 'Green_firework.png',
    'FireworksRocket_Purple': 'Purple_firework.png',
    'FireworksRocket_Red': 'Red_Fireworks.png',
    'FireworksRocket_White': 'Basic_fireworks.png',
    'FireworksRocket_Yellow': 'Yellow_firework.png',
    'FishingBait': 'Fishing_Bait.png',
    'FishingBaitAshlands': 'Hot_Fishing_Bait.png',
    'FishingBaitCave': 'Cold_Fishing_Bait.png',
    'FishingBaitDeepNorth': 'Frosty_Fishing_Bait.png',
    'FishingBaitForest': 'Mossy_Fishing_Bait.png',
    'FishingBaitMistlands': 'Misty_Fishing_Bait.png',
    'FishingBaitOcean': 'Heavy_Fishing_Bait.png',
    'FishingBaitPlains': 'Stingy_Fishing_Bait.png',
    'FishingBaitSwamp': 'Sticky_Fishing_Bait.png',
    'FistBjornClaw': 'Paws_of_the_Bear.png',
    'FistBjornUndeadClaw': 'Vilebone_Maulclaws.png',
    'FistFenrirClaw': 'Flesh_Rippers.png',
    'FistGold': 'Nord_Knucklechains.png',
    'FistGoldUncooked': 'Cast_Nord_Knucklechains.png',
    'FistGold_BloodLightning': 'Thunderblood_Knucklechains.png',
    'FistGold_FrostFire': 'Frostfire_Knucklechains.png',
    'FrostCore': 'Frostcore.png',
    'Frostwood': 'Timberwood.png',
    'GoblinDeepNorth': 'Captive_Fuling.png',
    'GoblinKing': 'Yagluth.png',
    'GoblinTotem': 'Fuling_Totem.png',
    'Greydwarf_Frozen': 'Greydwarf_(Deep_North).png',
    'HardAntler': 'Hard_Antler.png',
    'HelmetAshlandsMediumHood': 'Hood_of_Ask.png',
    'HelmetCarapace': 'Carapace_Helmet.png',
    'HelmetCelebration': 'Celebratory_Cap.png',
    'HelmetCrownofValheim': 'Crown_of_Valheim.png',
    'HelmetDNHeavy': 'Helmet_of_the_Protector.png',
    'HelmetDNMage': 'Headdress_of_the_Caller.png',
    'HelmetDNMediumHood': 'Hood_of_the_Vanguard.png',
    'HelmetDrake': 'Drake_Helmet.png',
    'HelmetDverger': 'Dverger_Circlet.png',
    'HelmetFishingHat': 'Fishing_Hat.png',
    'HelmetFlametal': 'Flametal_Helmet.png',
    'HelmetHat1': 'Tied_headscarf_blue.png',
    'HelmetHat10': 'Simple_cap_purple.png',
    'HelmetHat2': 'Twisted_headscarf_green.png',
    'HelmetHat3': 'Fur_cap_brown.png',
    'HelmetHat4': 'Extravagant_cap_green.png',
    'HelmetHat5': 'Simple_cap_red.png',
    'HelmetHat6': 'Tied_headscarf_yellow.png',
    'HelmetHat7': 'Twisted_headscarf_red.png',
    'HelmetHat8': 'Fur_cap_grey.png',
    'HelmetHat9': 'Extravagant_cap_orange.png',
    'HelmetLox': 'Lox_Fur_Hood.png',
    'HelmetMage': 'Eitr-weave_Hood.png',
    'HelmetMage_Ashlands': 'Hood_of_Embla.png',
    'HelmetMidsummerCrown': 'Midsummer_Crown.png',
    'HelmetOdin': 'Hood_of_Odin.png',
    'HelmetPointyHat': 'Pointy_hat.png',
    'HelmetStrawHat': 'Straw_hat.png',
    'HelmetSweatBand': 'Headband.png',
    'HelmetYule': 'Yule_Hat.png',
    'JuteBlue': 'Blue_Jute.png',
    'JuteRed': 'Red_Jute.png',
    'KnifeGold': 'Nord_Dagger.png',
    'KnifeGold_BloodLightning': 'Thunderblood_Dagger.png',
    'KnifeGold_FrostFire': 'Frostfire_Dagger.png',
    'Lantern': 'Dvergr_Lantern.png',
    'Lantern_DN': 'Snow_Lantern.png',
    'Lantern_hooded': 'Hooded_Lantern.png',
    'MaceGold': 'Nord_Mace.png',
    'MaceGold_BloodLightning': 'Thunderblood_Mace.png',
    'MaceGold_FrostFire': 'Frostfire_Mace.png',
    'MeadBaseBugRepellent': 'Mead_Base_-_Anti-Sting.png',
    'MeadBaseBzerker': 'Mead_Base_-_Berserkir.png',
    'MeadBaseEitrLingering': 'Mead_Base_-_Lingering_Eitr.png',
    'MeadBaseEitrMinor': 'Mead_Base_-_Minor_Eitr.png',
    'MeadBaseFrostResist': 'Mead_Base_-_Frost_Resistance.png',
    'MeadBaseHasty': 'Mead_Base_-_Ratatosk.png',
    'MeadBaseHealthLingering': 'Mead_Base_-_Lingering_Health.png',
    'MeadBaseHealthMajor': 'Mead_Base_-_Major_Healing.png',
    'MeadBaseHealthMedium': 'Mead_Base_-_Medium_Healing.png',
    'MeadBaseHealthMinor': 'Mead_Base_-_Minor_Healing.png',
    'MeadBaseLightFoot': 'Mead_Base_-_Lightfoot.png',
    'MeadBasePoisonResist': 'Mead_Base_-_Poison_Resistance.png',
    'MeadBaseStaminaLingering': 'Mead_Base_-_Lingering_Stamina.png',
    'MeadBaseStaminaMedium': 'Mead_Base_-_Medium_Stamina.png',
    'MeadBaseStaminaMinor': 'Mead_Base_-_Minor_Stamina.png',
    'MeadBaseStrength': 'Mead_Base_-_Troll_Endurance.png',
    'MeadBaseSwimmer': 'Mead_Base_-_Vananidir.png',
    'MeadBaseTamer': 'Mead_Base_-_Animal_Whispers.png',
    'MeadBaseTasty': 'Mead_Base_-_Tasty.png',
    'MeadBugRepellent': 'Anti-Sting_Concoction.png',
    'MeadBzerker': 'Berserkir_Mead.png',
    'MeadEitrLingering': 'Lingering_Eitr_Mead.png',
    'MeadEitrMinor': 'Minor_Eitr_Mead.png',
    'MeadFrostResist': 'Frost_Resistance_Mead.png',
    'MeadHasty': 'Tonic_of_Ratatosk.png',
    'MeadHealthLingering': 'Lingering_Healing_Mead.png',
    'MeadHealthMajor': 'Major_Healing_Mead.png',
    'MeadHealthMedium': 'Medium_Healing_Mead.png',
    'MeadHealthMinor': 'Minor_Healing_Mead.png',
    'MeadLightfoot': 'Lightfoot_Mead.png',
    'MeadPoisonResist': 'Poison_Resistance_Mead.png',
    'MeadStaminaLingering': 'Lingering_Stamina_Mead.png',
    'MeadStaminaMedium': 'Medium_Stamina_Mead.png',
    'MeadStaminaMinor': 'Minor_Stamina_Mead.png',
    'MeadStrength': 'Mead_of_Troll_Endurance.png',
    'MeadSwimmer': 'Draught_of_Vananidir.png',
    'MeadTamer': 'Brew_of_Animal_Whispers.png',
    'MeadTasty': 'Tasty_Mead.png',
    'MeadTrollPheromones': 'Love_Potion.png',
    'MoldArmorGoldChest': 'Mould_Breastplate_of_the_Protector.png',
    'MoldArmorGoldHelmet': 'Mould_Helmet_of_the_Protector.png',
    'MoldArmorGoldLegs': 'Mould_Trousers_of_the_Protector.png',
    'MoldArmorMageChest': 'Mould_Robes_of_the_Caller.png',
    'MoldArmorMageHelmet': 'Mould_Headdress_of_the_Caller.png',
    'MoldArmorMageLegs': 'Mould_Trousers_of_the_Caller.png',
    'MoldArmorMediumHelmet': 'Mould_Hood_of_the_Vanguard.png',
    'MoldArmorMediumLegs': 'Mould_Trousers_of_the_Vanguard.png',
    'MoldArmormediumChest': 'Mould_Chestpiece_of_the_Vanguard.png',
    'MoldAtgeir': 'Mould_Nord_Atgeir.png',
    'MoldAxe': 'Mould_Nord_Axe.png',
    'MoldAxe2H': 'Mould_Nord_Greataxe.png',
    'MoldBow': 'Mould_Nord_Bow.png',
    'MoldCrossbow': 'Mould_Nord_Crossbow.png',
    'MoldFistweapon': 'Mould_Nord_Knucklechains.png',
    'MoldKnife': 'Mould_Nord_Dagger.png',
    'MoldMace': 'Mould_Nord_Mace.png',
    'MoldMace2H': 'Mould_Nord_Sledge.png',
    'MoldShieldBuckler': 'Mould_Nord_Buckler.png',
    'MoldShieldRound': 'Mould_Nord_Shield.png',
    'MoldShieldTower': 'Mould_Nord_Greatshield.png',
    'MoldSpear': 'Mould_Nord_Spear.png',
    'MoldStaffOrbofAhri': 'Mould_Echo_Spike.png',
    'MoldStafffrostorbs': 'Mould_Northern_Vengeance.png',
    'MoldStaffspiritcaller': 'Mould_Spirit_Caller.png',
    'MoldStaffthunderblood': 'Mould_Lightning_Strike.png',
    'MoldSword': 'Mould_Nord_Sword.png',
    'MoldSword2H': 'Mould_Nord_Greatsword.png',
    'MoltenCore': 'Molten_Core.png',
    'Moose': 'Moose.png',
    'MooseHide': 'Moose_Hide.png',
    'QueensJam': "Queen's_Jam.png",
    'RawMeat': 'Boar_Meat.png',
    'Scythe': 'Scythe.png',
    'ScytheHandle': 'Scythe_Handle.png',
    'SeekerQueen': 'The_Queen.png',
    'ShieldBanded': 'Banded_Shield.png',
    'ShieldBlackmetal': 'Black_Metal_Shield.png',
    'ShieldBlackmetalTower': 'Black_Metal_Tower_Shield.png',
    'ShieldBoneTower': 'Bone_Tower_Shield.png',
    'ShieldBronzeBuckler': 'Bronze_Buckler.png',
    'ShieldCarapace': 'Carapace_Shield.png',
    'ShieldCarapaceBuckler': 'Carapace_Buckler.png',
    'ShieldFlametal': 'Flametal_Shield.png',
    'ShieldFlametalTower': 'Flametal_Tower_Shield.png',
    'ShieldGold': 'Nord_Shield.png',
    'ShieldGoldBuckler': 'Nord_Buckler.png',
    'ShieldGoldTower': 'Nord_Greatshield.png',
    'ShieldIronBuckler': 'Iron_Buckler.png',
    'ShieldIronTower': 'Iron_Tower_Shield.png',
    'ShieldSerpentscale': 'Serpent_Scale_Shield.png',
    'ShieldSilver': 'Silver_Shield.png',
    'ShieldWood': 'Wood_Shield.png',
    'ShieldWoodTower': 'Wood_Tower_Shield.png',
    'SilverNecklace': 'Silver_Necklace.png',
    'Skeleton_DeepNorth': 'Skeleton_(Deep_North).png',
    'SledgeGold': 'Nord_Sledge.png',
    'SledgeGold_BloodLightning': 'Thunderblood_Sledge.png',
    'SledgeGold_FrostFire': 'Frostfire_Sledge.png',
    'Sparkler': 'Sparkler.png',
    'SpearGold': 'Nord_Spear.png',
    'SpearGold_BloodLightning': 'Thunderblood_Spear.png',
    'SpearGold_FrostFire': 'Frostfire_Spear.png',
    'StaffClusterbomb': 'Staff_of_Fracturing.png',
    'StaffFireball': 'Staff_of_Embers.png',
    'StaffFrostOrbs': 'Northern_Vengeance.png',
    'StaffFrostOrbsUncooked': 'Cast_Northern_Vengeance.png',
    'StaffGreenRoots': 'Staff_of_the_Wild.png',
    'StaffIceShards': 'Staff_of_Frost.png',
    'StaffLightning': 'Dundr.png',
    'StaffOrbofAhri': 'Echo_Spike.png',
    'StaffOrbofAhriUncooked': 'Cast_Echo_Spike.png',
    'StaffRedTroll': 'Trollstav.png',
    'StaffShield': 'Staff_of_Protection.png',
    'StaffSkeleton': 'Dead_Raiser.png',
    'StaffSpiritCaller': 'Spirit_Caller.png',
    'StaffSpiritCallerUncooked': 'Cast_Spirit_Caller.png',
    'StaffThunderBlood': 'Lightning_Strike.png',
    'StaffThunderbloodUncooked': 'Cast_Lightning_Strike.png',
    'SwordBlackmetal': 'Black_Metal_Sword.png',
    'SwordBronze': 'Bronze_Sword.png',
    'SwordGold': 'Nord_Sword.png',
    'SwordGold_BloodLightning': 'Thunderblood_Sword.png',
    'SwordGold_FrostFire': 'Frostfire_Sword.png',
    'SwordIron': 'Iron_Sword.png',
    'SwordSilver': 'Silver_Sword.png',
    'THSwordGold': 'Nord_Greatsword.png',
    'THSwordGold_BloodLightning': 'Thunderblood_Greatsword.png',
    'THSwordGold_FrostFire': 'Frostfire_Greatsword.png',
    'TankardOdin': 'Mead_Horn_of_Odin.png',
    'Thunderstone': 'Thunder_Stone.png',
    'Torch': 'Torch.png',
    'TreasureChest_ashland_stone': 'Treasure_Chest.png',
    'TreasureChest_blackforest': 'Treasure_Chest.png',
    'TreasureChest_charredfortress': 'Treasure_Chest.png',
    'TreasureChest_deepnorth_village': 'Treasure_Chest.png',
    'TreasureChest_dvergr_loose_stone': 'Treasure_Chest.png',
    'TreasureChest_dvergrtower': 'Treasure_Chest.png',
    'TreasureChest_dvergrtown': 'Treasure_Chest.png',
    'TreasureChest_fCrypt': 'Treasure_Chest.png',
    'TreasureChest_forestcrypt': 'Treasure_Chest.png',
    'TreasureChest_forestcrypt_hildir': 'Treasure_Chest.png',
    'TreasureChest_heath': 'Treasure_Chest.png',
    'TreasureChest_heath_hildir': 'Treasure_Chest.png',
    'TreasureChest_meadows': 'Treasure_Chest.png',
    'TreasureChest_meadows_01': 'Treasure_Chest.png',
    'TreasureChest_meadows_02': 'Treasure_Chest.png',
    'TreasureChest_meadows_buried': 'Treasure_Chest.png',
    'TreasureChest_meadows_combat': 'Treasure_Chest.png',
    'TreasureChest_memorial_buried': 'Treasure_Chest.png',
    'TreasureChest_morkhalla': 'Treasure_Chest.png',
    'TreasureChest_mountaincave': 'Treasure_Chest.png',
    'TreasureChest_mountaincave_hildir': 'Treasure_Chest.png',
    'TreasureChest_mountains': 'Treasure_Chest.png',
    'TreasureChest_plains_stone': 'Treasure_Chest.png',
    'TreasureChest_plainsfortress_hildir': 'Treasure_Chest.png',
    'TreasureChest_sunkencrypt': 'Treasure_Chest.png',
    'TreasureChest_swamp': 'Treasure_Chest.png',
    'TreasureChest_trollcave': 'Treasure_Chest.png',
    'TrinketBlackDamageHealth': 'Bracelets_of_the_Brave.png',
    'TrinketBlackStamina': 'Evasion_Mantle.png',
    'TrinketBloodGoldHealth': 'Neckstabber.png',
    'TrinketBloodGoldStamina': 'Witch_Crown.png',
    'TrinketBronzeHealth': 'Heart_of_the_Forest.png',
    'TrinketBronzeStamina': 'Bronze_Pendant.png',
    'TrinketCarapaceEitr': 'Pulsating_Earrings.png',
    'TrinketChitinSwim': 'Fins_of_Destiny.png',
    'TrinketFlametalEitr': 'Jörmundling.png',
    'TrinketFlametalStaminaHealth': 'Brimstone.png',
    'TrinketIronHealth': 'Iron_Brooch.png',
    'TrinketIronStamina': 'Nimble_Anklet.png',
    'TrinketScaleStaminaDamage': 'Resounding_Shackle.png',
    'TrinketSilverDamage': 'Wolf_Sight.png',
    'TrinketSilverResist': 'Crystal_Heart.png',
    'TrophyBjorn': 'Bear_Trophy.png',
    'Unbjorn': 'Vile.png',
    'Upgrader0Armor': 'Wooden_Protection_Idol.png',
    'Upgrader0Weapon': 'Wooden_Battle_Idol.png',
    'Upgrader1Armor': 'Bronze_Protection_Idol.png',
    'Upgrader1Weapon': 'Bronze_Battle_Idol.png',
    'Upgrader2Armor': 'Iron_Protection_Idol.png',
    'Upgrader2Weapon': 'Iron_Battle_Idol.png',
    'Upgrader3Armor': 'Silver_Protection_Idol.png',
    'Upgrader3Weapon': 'Silver_Battle_Idol.png',
    'Upgrader4Armor': 'Black_Metal_Protection_Idol.png',
    'Upgrader4Weapon': 'Black_Metal_Battle_Idol.png',
    'Upgrader5Armor': 'Black_Marble_Protection_Idol.png',
    'Upgrader5Weapon': 'Black_Marble_Battle_Idol.png',
    'Upgrader6Armor': 'Flametal_Protection_Idol.png',
    'Upgrader6Weapon': 'Flametal_Battle_Idol.png',
    'Upgrader7Armor': 'Bloodgold_Protection_Idol.png',
    'Upgrader7Weapon': 'Bloodgold_Battle_Idol.png',
    'Wishbone': 'Wishbone.png',
    'Wisp': 'Wisp.png',
    'WitheredBone': 'Withered_Bone.png',
    'gd_king': 'The_Elder.png',
    'loot_chest_stone': 'Reinforced_Chest.png',
    'loot_chest_wood': 'Chest.png',
}


def split_words(prefab: str) -> list[str]:
    s = prefab.replace("_", " ")
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    return [w for w in s.split() if w]


def title_case(words: list[str]) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in words)


# SoftRef ids → streamer-friendly labels (wiki names)
DISPLAY_NAME = {
    'ArmorDress1': 'Simple Dress Brown',
    'ArmorDress10': 'Simple Dress Natural',
    'ArmorDress2': 'Shawl Dress Brown',
    'ArmorDress3': 'Beaded Dress Brown',
    'ArmorDress4': 'Simple Dress Blue',
    'ArmorDress5': 'Shawl Dress Blue',
    'ArmorDress6': 'Beaded Dress Blue',
    'ArmorDress7': 'Simple Dress Yellow',
    'ArmorDress8': 'Shawl Dress Yellow',
    'ArmorDress9': 'Beaded Dress Yellow',
    'ArmorHarvester1': 'Harvest Tunic',
    'ArmorHarvester2': 'Harvest Dress',
    'ArmorTunic1': 'Simple Tunic Blue',
    'ArmorTunic10': 'Simple Tunic Natural',
    'ArmorTunic2': 'Cape Tunic Blue',
    'ArmorTunic3': 'Beaded Tunic Blue',
    'ArmorTunic4': 'Simple Tunic Red',
    'ArmorTunic5': 'Cape Tunic Red',
    'ArmorTunic6': 'Beaded Tunic Red',
    'ArmorTunic7': 'Simple Tunic Yellow',
    'ArmorTunic8': 'Cape Tunic Yellow',
    'ArmorTunic9': 'Beaded Tunic Yellow',
    'BakedPoteitr': 'Baked Poteitr',
    'BarkaBranch': 'Frozen Branch',
    'CapeOdin': 'Cape of Odin',
    'CharredCogwheel': 'Charred Cogwheel',
    'CookedMeat': 'Cooked Boar Meat',
    'CuredSquirrelHamstring': 'Cured Squirrel Hamstring',
    'Dragon': 'Moder',
    'FeastAshlands_Material': 'Ashlands Gourmet Bowl',
    'FeastBlackforest_Material': 'Black Forest Buffet Platter',
    'FeastDeepNorth_Material': 'Northern Morning Fare',
    'FeastMeadows_Material': 'Whole Roasted Meadow Boar',
    'FeastMistlands_Material': 'Mushrooms Galore á la Mistlands',
    'FeastMountains_Material': "Hearty Mountain Logger's Stew",
    'FeastOceans_Material': "Sailor's Bounty",
    'FeastPlains_Material': 'Plains Pie Picnic',
    'FeastSwamps_Material': "Swamp Dweller's Delight",
    'FistBjornClaw': 'Paws of the Bear',
    'FistBjornUndeadClaw': 'Vilebone Maulclaws',
    'FistFenrirClaw': 'Flesh Rippers',
    'FistGold': 'Nord Knucklechains',
    'FistGoldUncooked': 'Cast Nord Knucklechains',
    'FistGold_BloodLightning': 'Thunderblood Knucklechains',
    'FistGold_FrostFire': 'Frostfire Knucklechains',
    'FreshSeaweed': 'Fresh Seaweed',
    'GiantBloodSack': 'Blood Clot',
    'GoblinKing': 'Yagluth',
    'GrapplingHook': 'Grappling Hook',
    'GreydwarfEye': 'Greydwarf Eye',
    'HelmetCelebration': 'Celebratory Cap',
    'HelmetCrownofValheim': 'Crown of Valheim',
    'HelmetFishingHat': 'Fishing Hat',
    'HelmetHat1': 'Blue Tied Headscarf',
    'HelmetHat10': 'Simple Cap Purple',
    'HelmetHat2': 'Twisted Headscarf Green',
    'HelmetHat3': 'Fur Cap Brown',
    'HelmetHat4': 'Extravagant Cap Green',
    'HelmetHat5': 'Simple Cap Red',
    'HelmetHat6': 'Tied Headscarf Yellow',
    'HelmetHat7': 'Twisted Headscarf Red',
    'HelmetHat8': 'Fur Cap Grey',
    'HelmetHat9': 'Extravagant Cap Orange',
    'HelmetMidsummerCrown': 'Midsummer Crown',
    'HelmetOdin': 'Hood of Odin',
    'HelmetPointyHat': 'Pointy Hat',
    'HelmetStrawHat': 'Straw Hat',
    'HelmetSweatBand': 'Headband',
    'HelmetYule': 'Yule Hat',
    'Hook': 'Hook',
    'MechanicalSpring': 'Mechanical Spring',
    'MoldArmorGoldChest': 'Mould Breastplate of the Protector',
    'MoldArmorGoldHelmet': 'Mould Helmet of the Protector',
    'MoldArmorGoldLegs': 'Mould Trousers of the Protector',
    'MoldArmorMageChest': 'Mould Robes of the Caller',
    'MoldArmorMageHelmet': 'Mould Headdress of the Caller',
    'MoldArmorMageLegs': 'Mould Trousers of the Caller',
    'MoldArmorMediumHelmet': 'Mould Hood of the Vanguard',
    'MoldArmorMediumLegs': 'Mould Trousers of the Vanguard',
    'MoldArmormediumChest': 'Mould Chestpiece of the Vanguard',
    'MoldAtgeir': 'Mould Nord Atgeir',
    'MoldAxe': 'Mould Nord Axe',
    'MoldAxe2H': 'Mould Nord Greataxe',
    'MoldBow': 'Mould Nord Bow',
    'MoldCrossbow': 'Mould Nord Crossbow',
    'MoldFistweapon': 'Mould Nord Knucklechains',
    'MoldKnife': 'Mould Nord Dagger',
    'MoldMace': 'Mould Nord Mace',
    'MoldMace2H': 'Mould Nord Sledge',
    'MoldShieldBuckler': 'Mould Nord Buckler',
    'MoldShieldRound': 'Mould Nord Shield',
    'MoldShieldTower': 'Mould Nord Greatshield',
    'MoldSpear': 'Mould Nord Spear',
    'MoldStaffOrbofAhri': 'Mould Echo Spike',
    'MoldStafffrostorbs': 'Mould Northern Vengeance',
    'MoldStaffspiritcaller': 'Mould Spirit Caller',
    'MoldStaffthunderblood': 'Mould Lightning Strike',
    'MoldSword': 'Mould Nord Sword',
    'MoldSword2H': 'Mould Nord Greatsword',
    'MooseKebab': 'Meat In Bread',
    'NeckTail': 'Neck Tail',
    'NeckTailGrilled': 'Grilled Neck Tail',
    'OatmealLingonberryJam': 'Oatmeal',
    'OvenPancake': 'Oven Pancake',
    'OvenPancakeUncooked': 'Oven Pancake Batter',
    'Pancakes': 'Pancakes',
    'QueenBee': 'Queen Bee',
    'RawMeat': 'Boar Meat',
    'ScorchingMedley': 'Scorching Medley',
    'Scythe': 'Scythe',
    'ScytheHandle': 'Scythe Handle',
    'SeekerAspic': 'Seeker Aspic',
    'SeekerQueen': 'The Queen',
    'SerpentScale': 'Serpent Scale',
    'SparklingShroomshake': 'Sparkling Shroomshake',
    'SpicyMarmalade': 'Spicy Marmalade',
    'StaffClusterbomb': 'Staff of Fracturing',
    'StaffFireball': 'Staff of Embers',
    'StaffFrostOrbs': 'Northern Vengeance',
    'StaffFrostOrbsUncooked': 'Cast Northern Vengeance',
    'StaffGreenRoots': 'Staff of the Wild',
    'StaffIceShards': 'Staff of Frost',
    'StaffLightning': 'Dundr',
    'StaffOrbofAhri': 'Echo Spike',
    'StaffOrbofAhriUncooked': 'Cast Echo Spike',
    'StaffRedTroll': 'Trollstav',
    'StaffShield': 'Staff of Protection',
    'StaffSkeleton': 'Dead Raiser',
    'StaffSpiritCaller': 'Spirit Caller',
    'StaffSpiritCallerUncooked': 'Cast Spirit Caller',
    'StaffThunderBlood': 'Lightning Strike',
    'StaffThunderbloodUncooked': 'Cast Lightning Strike',
    'TankardOdin': 'Mead Horn of Odin',
    'Unbjorn': 'Vile',
    'Bjorn': 'Bear',
    'Skeleton_Hildir': 'Brenna',
    'BogWitchKvastur': 'Kvastur',
    'Skeleton_Poison': 'Rancid Remains',
    'Greydwarf_Elite': 'Greydwarf Brute',
    'Greydwarf_Shaman': 'Greydwarf Shaman',
    'BlobElite': 'Oozer',
    'Writhan': 'Writhan',
    'Fenring_Cultist': 'Cultist',
    'Fenring_Cultist_Hildir': 'Geirrhafa',
    'Hatchling': 'Drake',
    'StoneGolem': 'Stone Golem',
    'Goblin': 'Fuling',
    'GoblinBrute': 'Fuling Berserker',
    'GoblinShaman': 'Fuling Shaman',
    'GoblinBrute_Hildir': 'Thungr',
    'GoblinShaman_Hildir': 'Zil',
    'BlobTar': 'Growth',
    'Dverger': 'Dvergr Rogue',
    'DvergerMage': 'Dvergr Mage',
    'DvergerAshlands': 'Ashlands Dvergr',
    'SeekerBrood': 'Seeker Brood',
    'SeekerBrute': 'Seeker Soldier',
    'Charred_Melee_Dyrnwyn': 'Lord Reto',
    'BonemawSerpent': 'Bonemaw',
    'Charred_Archer': 'Charred Marksman',
    'Charred_Twitcher': 'Charred Twitcher',
    'Charred_Mage': 'Charred Warlock',
    'Charred_Melee': 'Charred Warrior',
    'FallenValkyrie': 'Fallen Valkyrie',
    'BlobLava': 'Lava Blob',
    'FrozenKing': 'Kall Fimbulbringer',
    'Seal_Pup': 'Baby Seal',
    'GoblinDeepNorth': 'Captive Fuling',
    'ElakingMole': 'Eyeless One',
    'FallenWarrior': 'Fallen Warrior',
    'BlobFrost': 'Frost Blob',
    'TrollFrost': 'Gammeltroll',
    'JotunWitch': 'Hexen',
    'DvergerDeepNorth': 'Imprisoned Dvergr',
    'JotunWarrior': 'Krigen',
    'Moose_calf': 'Moose Calf',
    'ShadowPerson': 'Shadow',
    'BlobMork': 'Shapeless Pulp',
    'BlobMorkMini': 'Tiny Pulp',
    'GlowWorm': 'Luminous Larva',
    'UndeadBjornRibcage': 'Vile Ribcage',
    'Upgrader0Armor': 'Wooden Protection Idol',
    'Upgrader0Weapon': 'Wooden Battle Idol',
    'Upgrader1Armor': 'Bronze Protection Idol',
    'Upgrader1Weapon': 'Bronze Battle Idol',
    'Upgrader2Armor': 'Iron Protection Idol',
    'Upgrader2Weapon': 'Iron Battle Idol',
    'Upgrader3Armor': 'Silver Protection Idol',
    'Upgrader3Weapon': 'Silver Battle Idol',
    'Upgrader4Armor': 'Black Metal Protection Idol',
    'Upgrader4Weapon': 'Black Metal Battle Idol',
    'Upgrader5Armor': 'Black Marble Protection Idol',
    'Upgrader5Weapon': 'Black Marble Battle Idol',
    'Upgrader6Armor': 'Flametal Protection Idol',
    'Upgrader6Weapon': 'Flametal Battle Idol',
    'Upgrader7Armor': 'Bloodgold Protection Idol',
    'Upgrader7Weapon': 'Bloodgold Battle Idol',
    'UpgraderGlow': 'Glow Idol',
    'gd_king': 'The Elder',
}


def human_name(prefab: str) -> str:
    if prefab in DISPLAY_NAME:
        return DISPLAY_NAME[prefab]
    words = split_words(prefab)
    # Reorder common prefixes
    if len(words) >= 2 and words[0] in {
        "Sword",
        "Axe",
        "Mace",
        "Spear",
        "Knife",
        "Bow",
        "Arrow",
        "Shield",
        "Pickaxe",
        "Sledge",
        "Atgeir",
        "Battleaxe",
        "Crossbow",
        "Staff",
    }:
        return title_case(words[1:] + words[:1])
    if words and words[0] == "Armor" and len(words) >= 3:
        # ArmorBronzeChest → Bronze Chest
        return title_case(words[1:])
    return title_case(words)


def pretty_cmd_name(prefab: str, alias: str | None) -> str:
    return human_name(prefab)


def entry(prefab: str, alias: str | None, command: str | None = None, desc: str | None = None):
    amt = max(1, int(DEFAULT_AMOUNTS.get(prefab, 1)))
    name = pretty_cmd_name(prefab, alias)
    if amt > 1:
        name = f"{name} x{amt}"
    # Prefer economy-catalog command/alias (e.g. Unbjorn → #vile) over prefab-catalog.
    cmd = (
        ECONOMY_COMMANDS.get(prefab)
        or command
        or f"#{(alias or ECONOMY_ALIASES.get(prefab) or prefab).lower()}"
    )
    e = {
        "name": name,
        "cmd": cmd,
        "prefab": prefab,
    }
    cost = COIN_COSTS.get(prefab)
    if cost is not None:
        # Materials: unit × amount. PackPrice (seeds/crops/arrows/feasts): coinCost is pack.
        if prefab in PACK_PRICE and amt > 1:
            e["cost"] = int(cost)
        else:
            e["cost"] = int(cost) * amt
    if amt > 1:
        e["amount"] = amt
    if desc:
        e["desc"] = desc
    return e


def load_economy_meta(
    path: Path = ECONOMY_CATALOG,
) -> tuple[
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, str],
    dict[str, str],
    dict[str, str],
    dict[str, str],
    set[str],
]:
    """Map prefab → coinCost, defaultAmount, tier, command, alias, category, subcategory, packPrice."""
    if not path.is_file():
        print(f"WARNING: economy catalog missing at {path} — cards will omit 🪙")
        return {}, {}, {}, {}, {}, {}, {}, set()
    raw = json.loads(path.read_text())
    costs: dict[str, int] = {}
    amounts: dict[str, int] = {}
    tiers: dict[str, int] = {}
    commands: dict[str, str] = {}
    aliases: dict[str, str] = {}
    categories: dict[str, str] = {}
    subcategories: dict[str, str] = {}
    pack_price: set[str] = set()
    rows = raw.get("entries") or list((raw.get("byId") or {}).values())
    for row in rows:
        pid = row.get("id") or row.get("prefab")
        if not pid:
            continue
        pid = str(pid)
        try:
            costs[pid] = max(1, int(round(float(row.get("coinCost") or 1))))
        except (TypeError, ValueError):
            pass
        try:
            amt = int(row.get("defaultAmount") or 1)
            if amt > 1:
                amounts[pid] = amt
        except (TypeError, ValueError):
            pass
        try:
            if row.get("tier") is not None:
                tiers[pid] = max(0, min(7, int(row["tier"])))
        except (TypeError, ValueError):
            pass
        cmd = row.get("command")
        if isinstance(cmd, str) and cmd.strip():
            commands[pid] = cmd.strip() if cmd.strip().startswith("#") else f"#{cmd.strip()}"
        al = row.get("alias")
        if isinstance(al, str) and al.strip():
            aliases[pid] = al.strip().lstrip("#").lower()
        cat = row.get("category")
        if isinstance(cat, str) and cat.strip():
            categories[pid] = cat.strip().lower()
        sub = row.get("subcategory")
        if isinstance(sub, str) and sub.strip():
            subcategories[pid] = sub.strip()
        if row.get("packPrice") is True:
            pack_price.add(pid)
    return costs, amounts, tiers, commands, aliases, categories, subcategories, pack_price


def load_coin_costs(path: Path = ECONOMY_CATALOG) -> dict[str, int]:
    """Map prefab id → coinCost from Heim-Heim economy catalog."""
    costs, _, _, _, _, _, _, _ = load_economy_meta(path)
    return costs

GEAR_UNCOOKED_PREFIXES = (
    "Armor",
    "Helmet",
    "Cape",
    "Staff",
    "Shield",
    "Sword",
    "THSword",
    "Axe",
    "Battleaxe",
    "Mace",
    "Sledge",
    "Spear",
    "Atgeir",
    "Knife",
    "Bow",
    "Crossbow",
    "Fist",
)
GEAR_UNCOOKED_MISC = {
    "GenericMoldUncooked",
    "KeysGoldUncooked",
    "SmallPartsGoldUncooked",
}


def is_gear_uncooked(prefab: str) -> bool:
    if prefab in GEAR_UNCOOKED_MISC:
        return True
    if not prefab.endswith("Uncooked"):
        return False
    return prefab.startswith(GEAR_UNCOOKED_PREFIXES)


# ---- Item classification ----

WEAPON_PREFIX = {
    "Sword": "Swords",
    "THSword": "Swords",
    "Dyrnwyn": "Swords",
    "Axe": "Axes",
    "Battleaxe": "Axes",
    "Mace": "Maces & clubs",
    "Sledge": "Maces & clubs",
    "Club": "Maces & clubs",
    "Spear": "Spears",
    "Atgeir": "Spears",
    "Knife": "Knives",
    "Bow": "Bows",
    "Crossbow": "Bows",
    "Arrow": "Arrows & bolts",
    "Bolt": "Arrows & bolts",
    "Shield": "Shields",
    "Staff": "Magic",
    "Fist": "Fists",
    "Scythe": "Utility weapons",
    "Tankard": "Utility weapons",
    "Torch": "Utility weapons",
}

# Unified progression tiers (sets share one bucket per biome step)
TIER_ORDER = [
    "T0 · Meadows",
    "T1 · Black Forest",
    "T2 · Swamp",
    "T3 · Mountain",
    "T4 · Plains",
    "T5 · Mistlands",
    "T6 · Ashlands",
    "T7 · Deep North",
    "Special",
    "Other",
]

# Armor → unified tier (first substring match wins; Troll before Leather)
ARMOR_TIER_HINTS = [
    ("DeepNorth", "T7 · Deep North"),
    ("DNHeavy", "T7 · Deep North"),
    ("DNMedium", "T7 · Deep North"),
    ("DNMage", "T7 · Deep North"),
    ("HelmetDN", "T7 · Deep North"),
    ("Berserker", "T6 · Ashlands"),
    ("Rags", "T0 · Meadows"),
    ("Troll", "T1 · Black Forest"),
    ("Leather", "T0 · Meadows"),
    ("Bronze", "T1 · Black Forest"),
    ("Root", "T2 · Swamp"),
    ("Iron", "T2 · Swamp"),
    ("Fenring", "T3 · Mountain"),
    ("Wolf", "T3 · Mountain"),
    # Full Lox set (chest/legs/helmet/cape) stays with Padded on Plains
    ("Lox", "T4 · Plains"),
    ("Padded", "T4 · Plains"),
    ("Carapace", "T5 · Mistlands"),
    ("Eitr", "T5 · Mistlands"),
    ("Mage", "T5 · Mistlands"),
    ("Asksvin", "T6 · Ashlands"),
    ("Flametal", "T6 · Ashlands"),
    ("Ashlands", "T6 · Ashlands"),
]

# Capes / hoods that must land in a biome tier (not a separate Special bucket)
CAPE_TIER = {
    "CapeDeerHide": "T0 · Meadows",
    "CapeTrollHide": "T1 · Black Forest",
    "CapeWolf": "T3 · Mountain",
    "CapeLox": "T4 · Plains",
    "CapeLinen": "T4 · Plains",
    "CapeFeather": "T5 · Mistlands",
    "CapeAsh": "T6 · Ashlands",
    "CapeDeepNorth": "T7 · Deep North",
    "CapeDeepNorthMage": "T7 · Deep North",
    "CapeOdin": "T0 · Meadows",
}

# Core building / crafting mats often mis-tagged Misc or Food in the prefab catalog
CORE_MATERIAL_PREFABS = {
    "Wood",
    "FineWood",
    "RoundLog",  # Core wood
    "ElderBark",  # Ancient bark
    "Blackwood",
    "Frostwood",
    "YggdrasilWood",
    "BarkaBranch",
    "Chain",
    "WitheredBone",
    "AncientSeed",
    "Thunderstone",
    "BlackCore",
    "Softtissue",
    "MechanicalSpring",
    "Bloodbag",
    "Root",
    "SerpentScale",
    "Guck",
    "Ooze",
    "OozeMork",
    "Resin",
    "Coal",
    "Stone",
    "Flint",
    "Obsidian",
    "Crystal",
    "BlackMarble",
    "Grausten",
    "Chitin",
    "Feathers",
    "LeatherScraps",
    "DeerHide",
    "TrollHide",
    "WolfPelt",
    "LoxPelt",
    "SurtlingCore",
    "MoltenCore",
    "FrostCore",
    "CharredBone",
    "BonemawSerpentScale",
    "BonemawSerpentTooth",
    "GiantBloodSack",
    "WrithanRoots",
    "Needle",
    "FreezeGland",
    "GreydwarfEye",
    "JuteBlue",
    "JuteRed",
    "LinenThread",
    "QueenBee",
    "ProustitePowder",
    "WolfClaw",
    "WolfFang",
    "WolfHairBundle",
    "Ice",
    "SulfurStone",
}

# Keyword → tier for weapons / food / potions / materials (checked T7→T0)
TIER_KEYWORDS = [
    (
        "T7 · Deep North",
        (
            "deepnorth",
            "frostwood",
            "frostcore",
            "firconefrost",
            "frysling",
            "frostwisp",
            "frozenking",
            "elaking",
            "barka",
            "helmetdn",
            "dnheavy",
            "dnmedium",
            "dnmage",
            "bjorn",
            "moose",
            "oatflour",
            "oatmilk",
            "oatseeds",
            "poteitr",
            "kale",
        ),
    ),
    (
        "T6 · Ashlands",
        (
            "flametal",
            "asksvin",
            "ashlands",
            "grausten",
            "charred",
            "morgen",
            "slayer",
            "berserkir",
            "staffredtroll",
            "flametalore",
            "sulfur",
            "proustite",
            "flametalweapon",
            "volture",
        ),
    ),
    (
        "T5 · Mistlands",
        (
            "carapace",
            "eitr",
            "mage",
            "jotun",
            "mistlands",
            "blackcore",
            "softtissue",
            "refinedeitr",
            "seeker",
            "scalehide",
            "bukeperries",
            "misthare",
            "magecap",
            "royaljelly",
            "dverger",
            "gjall",
            "tick",
            "yggdrasil",
            "wispthroat",
            "sap",
            "haremeat",
            "bugmeat",
            "cookedchicken",
            "honeyglazedchicken",
            "cookedegg",
            "mushroomomelette",
            "powdereddragonegg",
        ),
    ),
    (
        "T4 · Plains",
        (
            "blackmetal",
            "padded",
            "lox",
            "barley",
            "flax",
            "cloudberry",
            "tar",
            "deathsquito",
            "goblin",
            "fuling",
            "needle",
            "bread",
            "bloodpudding",
            "fishwraps",
            "eyescream",
            "spice",
            "salad",
            "meatplatter",
            "loxmeat",
            "chickenmeat",
            "chickenegg",
        ),
    ),
    (
        "T3 · Mountain",
        (
            "silver",
            "wolf",
            "fenring",
            "obsidian",
            "freeze",
            "frost",
            "drake",
            "onion",
            "crystal",
            "cultist",
            "ulv",
            "hatchling",
            "wolfjerky",
            "wolfmeat",
            "dragonegg",
        ),
    ),
    (
        "T2 · Swamp",
        (
            "iron",
            "root",
            "ancientbark",
            "corewood",
            "turnip",
            "guck",
            "chain",
            "wither",
            "entrails",
            "bloodbag",
            "ooze",
            "surtling",
            "leech",
            "draugr",
            "serpent",
            "poison",
            "abomination",
            "serpentmeat",
            "sausages",
            "sausage",
        ),
    ),
    (
        "T1 · Black Forest",
        (
            "bronze",
            "copper",
            "tin",
            "troll",
            "finewood",
            "carrot",
            "deer",
            "greydwarf",
            "skeleton",
            "thistle",
            "blueberr",
            "yellowmushroom",
            "mushroomsyellow",
            "queensjam",
            "boarjerky",
            "deerstew",
            "deermeat",
            "mincemeat",
            "mashedmeat",
            "macebronze",
            "atgierbronze",
            "spearbronze",
            "swordbronze",
            "axebronze",
            "pickaxebronze",
            "shieldbronze",
            "bowfinewood",
        ),
    ),
    (
        "T0 · Meadows",
        (
            "roundlog",
            "wood",
            "stone",
            "flint",
            "leather",
            "rag",
            "resin",
            "feather",
            "honey",
            "dandelion",
            "raspberr",  # Meadows berry
            "cookedmeat",
            "cookedboarmeat",
            "grilledneck",
            "grilled",
            "necktail",
            "rawmeat",
            "boarmeat",
            "rottenmeat",
            "torch",
            "shieldwood",
            "arrowwood",
            "arrowflint",
            "knifeflint",
            "spearflint",
            "axestone",
            "pickaxeantler",
            "pickaxestone",
            "club",
            "tankard",
            "meadhealthminor",
            "meadstaminaminor",
            "meadtastyminor",
            "meadbasehealthminor",
            "meadbasestaminaminor",
            "meadbasetasty",
        ),
    ),
]

FOOD_COOKED = re.compile(r"^(Cooked|Grilled|Smoke|SerpentMeatCooked|FishCooked)", re.I)
# Word-boundary style: avoid matching "Mead" inside "Meadows"
POTION_ITEM = re.compile(
    r"(?:^|_)(?:Mead|MeadBase|BarleyWine|BarleyWineBase|Flask|Potion)",
    re.I,
)
POTION_NAME = re.compile(r"^(Mead|MeadBase|BarleyWine|BarleyWineBase|Flask|Potion)", re.I)
FOOD_RAW = re.compile(r"(Meat|Egg|Fish|Tail|Blubber)$", re.I)
# Moder nest egg looks like *Egg but is a Mountain summon material
NOT_FOOD_ITEMS = {"DragonEgg"}
FOOD_CROP = {
    "Carrot",
    "Turnip",
    "Onion",
    "Barley",
    "Flax",
    "Mushroom",
    "Raspberry",
    "Blueberries",
    "Cloudberry",
    "Honey",
    "Dandelion",
    "Thistle",
    "JotunPuffs",
    "Magecap",
    "Fiddleheadfern",
    "Oat",
    "OatFlour",
    "OatMilk",
    "Kale",
    "Poteitr",
    "Vineberry",
    "Lingonberry",
    "RoyalJelly",
}

# Misc-catalog drops that are Mountain/crafting materials (not Utility & oddities)
FORCE_MATERIAL_PREFABS = {
    "WolfClaw",
    "WolfFang",
    "WolfHairBundle",
    "AskBladder",
    "AsksvinCarrionNeck",
    "AsksvinCarrionPelvic",
    "AsksvinCarrionRibcage",
    "AsksvinCarrionSkull",
    "BjornPaw",
    "MoleClaws",
    "MooseSinew",
    "MorgenHeart",
    "MorgenSinew",
    "Mandible",
    "Ectoplasm",
    "YmirRemains",
    "CharredBone",
    "Charredskull",
    "Leatherstraps",
    "NornThread",
    "Voidplasm",
    "FrozenFuel",
    "BarrelRings",
    "ElakingHairBundle",
    "FragrantBundle",
    "GhostSkull",
    "LargeBone",
    "GlowWorm",
    "HatefulBlood",
    "CeramicPlate",
    "Pot_Shard_Green",
    "Pot_Shard_Red",
    "YagluthDrop",
    "QueenDrop",
    "FaderDrop",
    "FaderEmber",
    "FrozenKingDrop",
    "Chain",
    "LinenThread",
    "ElderBark",
    "RoundLog",
    "Needle",
    "FreezeGland",
    "Root",
    "HardAntler",
}


def is_nord_weapon(prefab: str) -> bool:
    """Wiki Nord SoftRefs (*Gold finished) — Deep North weapons, not cosmetics."""
    if prefab.endswith("Uncooked") or prefab.startswith("Mold"):
        return False
    if prefab.endswith(("_FrostFire", "_BloodLightning")) and "Gold" in prefab:
        return True
    return prefab in {
        "SwordGold",
        "THSwordGold",
        "AxeGold",
        "BattleaxeGold",
        "MaceGold",
        "SledgeGold",
        "SpearGold",
        "AtgeirGold",
        "KnifeGold",
        "BowGold",
        "CrossbowGold",
        "FistGold",
        "ShieldGold",
        "ShieldGoldBuckler",
        "ShieldGoldTower",
    }


def is_cosmetic_gear(prefab: str) -> bool:
    # Catalog SoT when present
    eco = ECONOMY_CATEGORIES.get(prefab)
    if eco in ("weapons", "armor", "materials") and (
        prefab.startswith("Mold") or prefab.endswith("Uncooked")
    ):
        return False
    if eco == "weapons" and is_nord_weapon(prefab):
        return False
    if eco == "cosmetics":
        return True
    if ECONOMY_SUBCATEGORIES.get(prefab) == "cosmetic":
        return True
    # Finished Nord SoftRefs are weapons (wiki Deep North)
    if is_nord_weapon(prefab):
        return False
    # SoftRef Mold* / gear Uncooked are armor|weapons — not Cosmetics
    if prefab.startswith("Mold") or (
        prefab.endswith("Uncooked")
        and prefab.startswith(
            (
                "Sword",
                "THSword",
                "Axe",
                "Battleaxe",
                "Mace",
                "Sledge",
                "Spear",
                "Atgeir",
                "Knife",
                "Bow",
                "Crossbow",
                "Shield",
                "Fist",
                "Staff",
                "Armor",
                "Helmet",
                "Cape",
            )
        )
    ):
        return False
    if prefab.endswith("Uncooked"):
        return False
    return bool(
        re.search(
            r"(?i)(Dress|Tunic|Harvester|HelmetHat|HelmetCelebration|HelmetYule|"
            r"HelmetOdin|HelmetPointy|HelmetStraw|HelmetSweat|HelmetMidsummer|"
            r"HelmetFishing|CapeOdin|ArmorGold|TankardOdin)",
            prefab,
        )
    )


def cosmetics_section(prefab: str) -> str:
    """Single Cosmetics chip — Hildir/Odin vanity (no Cosmetic weapons)."""
    return "Cosmetic armor"


_CATALOG_WEAPON_SUB = {
    "swords": "Swords",
    "axes": "Axes",
    "maces": "Maces & clubs",
    "spears": "Spears",
    "knives": "Knives",
    "bows": "Bows",
    "arrows": "Arrows & bolts",
    "shields": "Shields",
    "magic": "Magic",
    "fists": "Fists",
    "utility": "Utility weapons",
    "other": "Other weapons",
}


def weapon_section(prefab: str) -> str:
    eco_sub = ECONOMY_SUBCATEGORIES.get(prefab)
    if eco_sub in _CATALOG_WEAPON_SUB:
        return _CATALOG_WEAPON_SUB[eco_sub]
    if prefab.startswith("MoldFist") or prefab.startswith("Fist"):
        return "Fists"
    for prefix, section in WEAPON_PREFIX.items():
        if prefab.startswith(prefix):
            return section
    # MoldSword / MoldMace / … → strip Mold then rematch
    if prefab.startswith("Mold") and len(prefab) > 4:
        stem = prefab[4:]
        if stem.startswith("Fist"):
            return "Fists"
        for prefix, section in WEAPON_PREFIX.items():
            if stem.startswith(prefix):
                return section
    if prefab.startswith("TurretBolt") or prefab.startswith("Turret"):
        return "Arrows & bolts"
    if "Bomb" in prefab or "Grenade" in prefab:
        return "Throwables"
    return "Other weapons"


def armor_section(prefab: str) -> str:
    if prefab in CAPE_TIER:
        return CAPE_TIER[prefab]
    if prefab.startswith("Cape"):
        # Unknown cape — try material keywords, else progression_tier
        return progression_tier(prefab)
    if prefab.startswith("Trinket"):
        return progression_tier(prefab)
    if (
        "DNHeavy" in prefab
        or "DNMedium" in prefab
        or "DNMage" in prefab
        or "HelmetDN" in prefab
        or "DeepNorth" in prefab
    ):
        return "T7 · Deep North"
    for key, section in ARMOR_TIER_HINTS:
        if key.lower() in prefab.lower():
            return section
    return progression_tier(prefab)


def progression_tier(prefab: str) -> str:
    """Biome-step tier for full sets (weapons / food / potions / materials)."""
    if prefab in ECONOMY_TIERS:
        return TIER_LABEL.get(ECONOMY_TIERS[prefab], "Other")
    p = prefab.lower()
    # Capes / odd armor-adjacent pieces already handled for armor tab
    for tier, keys in TIER_KEYWORDS:
        for key in keys:
            # Unbjorn (Plains Vile) must not match Deep North "bjorn"
            if key == "bjorn" and "unbjorn" in p:
                continue
            if key in p:
                return tier
    if prefab.startswith(("Mead", "MeadBase", "BarleyWine", "BarleyWineBase")):
        # Mead tiers by suffix when keywords miss
        if any(x in p for x in ("lingering", "major", "frostresist", "poisonresist", "barley")):
            if "barley" in p:
                return "T4 · Plains"
            if "frost" in p:
                return "T3 · Mountain"
            if "poison" in p:
                return "T2 · Swamp"
            return "T2 · Swamp"
        return "T0 · Meadows"
    return "Other"


def is_potion_item(prefab: str) -> bool:
    return bool(POTION_NAME.match(prefab) or POTION_ITEM.search(prefab))


def potion_section(prefab: str) -> str:
    if prefab.startswith("MeadBase") or prefab.startswith("BarleyWineBase"):
        return "Bases"
    if prefab.startswith("BarleyWine"):
        return "Wines"
    if prefab.startswith("Mead"):
        return "Meads"
    if "Flask" in prefab or "Potion" in prefab:
        return "Flasks & potions"
    return "Other potions"


def is_feast_item(prefab: str) -> bool:
    """Biome feast platters (not the unrelated Feaster prefab)."""
    return prefab.startswith("Feast") and prefab != "Feaster"


def food_section(prefab: str) -> str:
    # Prefer Heim-Heim catalog subcategory (builder SoT)
    eco = ECONOMY_SUBCATEGORIES.get(prefab)
    if eco in {
        "Feasts",
        "Raw ingredients",
        "Uncooked",
        "Cooked meals",
        "Prepared dishes",
        "Crops & forage",
    }:
        return eco
    if is_feast_item(prefab):
        return "Feasts"
    # Uncooked doughs / pies before "pie" / prepared heuristics — never gear molds
    if prefab.endswith("Uncooked") and not is_gear_uncooked(prefab):
        return "Uncooked"
    if FOOD_COOKED.search(prefab) or prefab.startswith(("Cooked", "Smoked", "Grilled")):
        return "Cooked meals"
    if prefab.startswith(
        ("Spice", "Baked", "Oven", "Mashed", "Mince", "Marinated", "Seeker", "Shocklate", "Sizzling", "Sparkling", "Scorching", "Fiery", "Pulled", "Magically", "GreydwarfSurprise", "Viking", "SealSoup", "Pancakes", "Lingondricka")
    ):
        return "Prepared dishes"
    if any(
        x in prefab
        for x in (
            "Pie",
            "Soup",
            "Stew",
            "Sauce",
            "Skewer",
            "Pancake",
            "Broth",
            "Aspic",
            "Medley",
            "Smoothie",
            "Shake",
            "Cupcake",
            "Ham",
            "Jerky",
            "Salad",
            "Platter",
            "Omelette",
            "Marmalade",
            "Wraps",
            "Pudding",
            "Bread",
            "Sausages",
            "Jam",
            "Pulled",
            "Sauce",
            "Porridge",
        )
    ):
        return "Prepared dishes"
    # Crafting guts / thistle sit with raw cook ingredients, not crop bushes
    if prefab in {"Entrails", "Thistle", "Bloodbag", "Ooze", "Larva"}:
        return "Raw ingredients"
    if prefab in FOOD_CROP or any(
        prefab.startswith(x)
        for x in (
            "Mushroom",
            "Berry",
            "Honey",
            "Onion",
            "Carrot",
            "Turnip",
            "Barley",
            "Lingon",
            "Vineberry",
            "Pukeberr",
            "FreshSeaweed",
            "Poteitr",
            "Oat",
            "Kale",
        )
    ):
        return "Crops & forage"
    if (
        FOOD_RAW.search(prefab)
        or prefab.endswith("Meat")
        or "Meat" in prefab
        or prefab
        in {
            "WolfMeat",
            "DeerMeat",
            "BjornMeat",
            "BugMeat",
            "MooseMeat",
            "RottenMeat",
            "BoneMawSerpentMeat",
            "SealBlubber",
            "Larva",
            "NeckTail",
            "Entrails",
        }
    ):
        return "Raw ingredients"
    return "Prepared dishes"


def is_food_item(prefab: str) -> bool:
    """Meats / meals / forage that the catalog often tags as Misc."""
    if prefab in NOT_FOOD_ITEMS:
        return False
    if is_potion_item(prefab):
        return False
    if is_gear_uncooked(prefab):
        return False
    if prefab.startswith(("Staff", "Armor", "Helmet", "Cape", "Trophy", "Pickable")):
        return False
    # Economy catalog already classified
    eco_cat = ECONOMY_CATEGORIES.get(prefab)
    if eco_cat == "food":
        return True
    if eco_cat in ("weapons", "armor", "cosmetics", "materials", "potions", "misc", "curses"):
        return False
    p = prefab.lower()
    if prefab in FOOD_CROP:
        return True
    if FOOD_COOKED.search(prefab) or (FOOD_RAW.search(prefab) and prefab not in NOT_FOOD_ITEMS):
        return True
    if prefab.endswith(("Meat", "Skewer", "Jerky", "Blubber")):
        return True
    if prefab.endswith("Uncooked") and not is_gear_uncooked(prefab):
        return True
    if "meat" in p and not prefab.startswith("Trophy"):
        return True
    if any(
        x in p
        for x in (
            "pie",
            "soup",
            "stew",
            "sauce",
            "pancake",
            "broth",
            "aspic",
            "medley",
            "smoothie",
            "shake",
            "cupcake",
            "sausage",
            "pudding",
            "omelette",
            "marmalade",
            "wraps",
            "salad",
            "platter",
            "porridge",
            "dricka",
            "kebab",
            "ham",
            "berry",
            "seaweed",
            "lingon",
            "vineberry",
            "pukeberr",
            "feast",
            "spice",
        )
    ):
        return True
    if prefab.startswith(("Cooked", "Smoked", "Grilled", "Feast", "Spice", "Baked", "Oven")):
        return True
    if prefab.endswith("Uncooked"):
        return True
    return False


def is_accessory_item(prefab: str) -> bool:
    """Megingjord / Wisplight only (Wishbone → Materials Boss & rare drops)."""
    return prefab in {"BeltStrength", "Demister"}


def is_trinket_item(prefab: str) -> bool:
    """Wiki Trinkets page SoftRefs — separate from Accessories."""
    return prefab.startswith("Trinket")


def is_weapon_like(prefab: str) -> bool:
    return prefab.startswith(
        (
            "Sword",
            "THSword",
            "Dyrnwyn",
            "Axe",
            "Battleaxe",
            "Mace",
            "Sledge",
            "Club",
            "Spear",
            "Atgeir",
            "Knife",
            "Bow",
            "Crossbow",
            "Arrow",
            "Bolt",
            "TurretBolt",
            "Shield",
            "Staff",
        )
    )


def is_tool_item(prefab: str) -> bool:
    p = prefab.lower()
    if prefab.startswith(("Hammer", "Hoe", "Cultivator", "Pickaxe", "FishingRod")):
        return True
    if "harpoon" in p:
        return True
    return False


def looks_like_material(prefab: str) -> bool:
    """Rescue core mats mis-tagged as Misc/Food so RoundLog / ElderBark / etc. are never missed."""
    if prefab in CORE_MATERIAL_PREFABS:
        return True
    if prefab.startswith(
        (
            "Pickable",
            "TreasureChest",
            "loot_chest",
            "LootSpawner",
            "Vegvisir",
            "HealthUpgrade",
            "HildirKey",
            "Trinket",
            "Armor",
            "Helmet",
            "Cape",
            "Feast",
            "Spice",
            "Mold",
            "THSword",
            "Orb",
        )
    ):
        return False
    p = prefab.lower()
    if "projectile" in p or "ragdoll" in p:
        return False
    if prefab.endswith(("Ore", "Scrap", "Hide", "Pelt", "Core")):
        return True
    if any(
        x in p
        for x in (
            "roundlog",
            "elderbark",
            "blackwood",
            "frostwood",
            "yggdrasilwood",
            "finewood",
        )
    ):
        return True
    # Heuristic: material_section recognized a real family (not the catch-all)
    if material_section(prefab) != "Crafting parts" and not is_weapon_like(prefab):
        # Avoid pulling random Misc junk that substring-matches "iron" etc. via section only
        if any(
            x in p
            for x in (
                "wood",
                "bark",
                "ore",
                "scrap",
                "hide",
                "pelt",
                "resin",
                "coal",
                "flint",
                "obsidian",
                "crystal",
                "chitin",
                "scale",
                "wool",
                "entrails",
                "guck",
                "bone",
                "feather",
                "bloodbag",
                "chain",
                "core",
            )
        ):
            return True
    return False


def material_section(prefab: str) -> str:
    eco_sub = ECONOMY_SUBCATEGORIES.get(prefab)
    if eco_sub == "Seeds":
        return "Seeds"
    if eco_sub == "Boss & rare drops":
        return "Boss & rare drops"
    if prefab in {
        "DragonEgg",
        "Wishbone",
        "CryptKey",
        "AncientSeed",
        "WitheredBone",
        "GoblinTotem",
        "DragonTear",
        "YagluthDrop",
        "QueenDrop",
        "FaderDrop",
        "Thunderstone",
        "BloodGoldKey",
        "DvergrKey",
        "Sealbreaker",
    } or prefab.startswith("HildirKey"):
        return "Boss & rare drops"
    if prefab == "DragonEgg":
        return "Boss & rare drops"
    p = prefab.lower()
    if prefab == "AncientSeed":
        pass  # Elder key — not plantable Seeds
    elif prefab in {
        "PineCone",
        "FirCone",
        "FirConeFrost",
        "Acorn",
        "BeechSeeds",
        "BirchSeeds",
        "CarrotSeeds",
        "TurnipSeeds",
        "OnionSeeds",
        "KaleSeeds",
        "OatSeeds",
        "PoteitrSeeds",
    } or (prefab.endswith("Seeds") or prefab.endswith("Cone")):
        return "Seeds"
    if prefab == "Pukeberries":
        return "Crafting parts"
    # Mountain wolf parts — crafting mats, not mounts
    if prefab in {"WolfClaw", "WolfFang", "WolfHairBundle"}:
        return "Crafting parts"
    # Trophies first — never let metal substrings steal them
    if prefab.startswith("Trophy") or "trophy" in p:
        return "Boss & rare drops"
    if any(
        x in p
        for x in (
            "wood",
            "roundlog",
            "finewood",
            "corewood",
            "yggdrasilwood",
            "elderbark",
            "blackwood",
            "frostwood",
            "barkabranch",
        )
    ):
        return "Wood & plant"
    if prefab in {"Root", "WrithanRoots"} or p.endswith("roots"):
        return "Wood & plant"
    if prefab in {"BlackMarble", "Grausten", "Ice", "SulfurStone"} or any(
        x in p for x in ("stone", "flint", "obsidian", "crystal", "thunderstone", "grausten")
    ):
        return "Stone & crystal"
    # Hides / fiber before metals (LeatherScraps ends with scrap)
    if any(
        x in p
        for x in (
            "hide",
            "leather",
            "pelt",
            "wool",
            "hair",
            "scale",
            "chitin",
            "carapace",
            "jute",
            "linen",
            "feather",
        )
    ):
        return "Hides & scales"
    if prefab.endswith("Core") or any(
        x in p for x in ("surtlingcore", "blackcore", "frostcore", "moltencore")
    ):
        return "Boss & rare drops"
    if any(
        x in p
        for x in (
            "bloodbag",
            "ooze",
            "guck",
            "entrails",
            "freezegland",
            "greydwarfeye",
            "needle",
            "wolfclaw",
            "wolffang",
            "chain",
            "proustite",
            "queenbee",
            "ectoplasm",
            "mandible",
            "sinew",
            "bladder",
            "carrion",
            "resin",
            "coal",
            "withbone",
            "withere",
            "charredbone",
            "bonefragments",
        )
    ) or prefab in {"WitheredBone", "CharredBone", "Chain", "Ooze", "Bloodbag", "Needle"}:
        return "Crafting parts"
    metal_prefabs = {
        "Copper",
        "Tin",
        "Iron",
        "Silver",
        "Bronze",
        "BlackMetal",
        "Flametal",
        "FlametalNew",
        "TinOre",
        "CopperOre",
        "SilverOre",
        "FlametalOre",
        "FlametalOreNew",
        "GoldOre",
        "IronOre",
        "IronScrap",
        "CopperScrap",
        "BronzeScrap",
        "BlackMetalScrap",
        "BronzeNails",
    }
    if prefab in metal_prefabs or (
        not prefab.startswith("Trinket")
        and (
            any(x in p for x in ("bronze", "copper", "blackmetal", "flametal", "ironscrap"))
            or p.endswith("ore")
            or (p.endswith("scrap") and "leather" not in p)
            or prefab in {"Silver", "Iron", "Tin", "Copper", "Bronze"}
        )
    ):
        return "Metals"
    if any(x in p for x in ("boss", "egg", "queen", "eitr", "dragontear", "yagluth", "fader", "ymir")):
        return "Boss & rare drops"
    if any(x in p for x in ("coin", "amber", "ruby", "pearl", "gem", "silvernecklace")):
        return "Valuables"
    return "Crafting parts"


def should_skip_item(prefab: str) -> bool:
    """Drop world pickables / projectiles — not useful Twitch targets."""
    if prefab.startswith(("Beard", "Hair", "Player", "Pickable")):
        return True
    if "projectile" in prefab.lower():
        return True
    if "ragdoll" in prefab.lower() or prefab.endswith("Corpse"):
        return True
    return False


def misc_section(prefab: str) -> str:
    p = prefab.lower()
    if (
        "treasure" in p
        or "chest" in p
        or "coffer" in p
        or prefab.startswith("loot_")
        or prefab
        in {
            "Amber",
            "AmberPearl",
            "AncientCoin",
            "Coins",
            "Gold",
            "Ruby",
            "SilverNecklace",
            "AncientGemstoneBlack",
            "AncientGemstoneGreen",
            "AncientGemstoneOrange",
            "AncientGemstonePurple",
            "GemstoneBlue",
            "GemstoneGreen",
            "GemstoneRed",
        }
    ):
        return "Treasure"
    if is_accessory_item(prefab) or is_trinket_item(prefab) or prefab.startswith("Saddle") or prefab == "AsksvinEgg":
        return "Accessories"
    if prefab.startswith("FishingBait"):
        return "Fishing bait"
    if any(
        x in p
        for x in ("torch", "lantern", "candle", "firework", "sparkler", "firepit", "campfire")
    ):
        return "Light sources"
    if prefab in {"Shovel", "GrapplingHook", "Hook", "IceShoes", "IceSkates"}:
        return "Utility & oddities"
    if "trophy" in p:
        return "Trophies"
    return "Utility & oddities"


def classify_item(it: dict) -> tuple[str, str]:
    """Return (tab, section)."""
    prefab = it["prefab"]
    cat = it.get("category") or "Misc"

    # Heim-Heim catalog category is SoT when present (stops Uncooked-gear → Food re-slop)
    eco = ECONOMY_CATEGORIES.get(prefab)
    if eco == "potions":
        return "potions", potion_section(prefab)
    if eco == "food":
        return "food", food_section(prefab)
    if eco == "cosmetics":
        return "cosmetics", cosmetics_section(prefab)
    if eco == "weapons":
        return "weapons", weapon_section(prefab)
    if eco == "armor":
        return "armor", armor_section(prefab)
    if eco == "materials":
        return "materials", material_section(prefab)
    if eco == "curses":
        sub = ECONOMY_SUBCATEGORIES.get(prefab) or "Good"
        return "curses", sub if sub in ("Good", "Bad") else "Good"
    if eco == "misc":
        sub = ECONOMY_SUBCATEGORIES.get(prefab) or misc_section(prefab)
        return "misc", sub

    # SoftRef Mold* / *GoldUncooked: trust economy catalog (armor|weapons|materials)
    if prefab.startswith("Mold") or (
        prefab.endswith("Uncooked")
        and not ECONOMY_CATEGORIES.get(prefab) == "food"
    ):
        eco = ECONOMY_CATEGORIES.get(prefab)
        if eco == "armor":
            return "armor", armor_section(prefab)
        if eco == "weapons":
            return "weapons", weapon_section(prefab)
        if eco == "materials":
            return "materials", material_section(prefab)

    if is_cosmetic_gear(prefab):
        return "cosmetics", cosmetics_section(prefab)

    if is_potion_item(prefab):
        return "potions", potion_section(prefab)
    if prefab.startswith("FishingBait"):
        return "misc", "Fishing bait"

    if prefab.startswith("Upgrader"):
        return "materials", "Crafting parts"
    if prefab == "ScytheHandle":
        return "materials", "Crafting parts"
    if is_tool_item(prefab) or prefab == "Scythe":
        # Hammer/Hoe/Pickaxe/Scythe live under Weapons — no Misc Tools chip
        return "weapons", "Utility weapons"
    if prefab.startswith("Torch") or prefab.startswith(("Lantern", "FireworksRocket")) or prefab in (
        "CandleWick",
        "Sparkler",
    ):
        return "misc", "Light sources"
    if is_weapon_like(prefab) or prefab.startswith("Tankard"):
        if prefab.startswith("Tankard") and prefab != "TankardOdin":
            return "weapons", "Utility weapons"
        if prefab == "TankardOdin":
            return "cosmetics", "Cosmetic armor"
        return "weapons", weapon_section(prefab)

    # Wiki Accessories + Trinkets + mounts (unified Accessories chip)
    if is_accessory_item(prefab) or is_trinket_item(prefab) or prefab.startswith("Saddle") or prefab == "AsksvinEgg":
        return "misc", "Accessories"

    # Armor wearables before material keyword rescue
    if (
        prefab.startswith("SP_Armor")
        or prefab.startswith("Armor")
        or prefab.startswith("Helmet")
        or prefab.startswith("Cape")
    ):
        return "armor", armor_section(prefab)

    # Moder nest egg — Mountain rare summon mat (never Food / Misc junk)
    if prefab == "DragonEgg":
        return "materials", "Boss & rare drops"

    # Wolf parts / sinews / boss scraps — Materials (not Utility & oddities)
    if prefab in FORCE_MATERIAL_PREFABS:
        return "materials", material_section(prefab)

    # Food before material rescue — WolfMeat / meals must not sit in Utility
    if cat == "Food" or is_food_item(prefab):
        return "food", food_section(prefab)

    # Core mats (RoundLog, ElderBark, Bloodbag, BlackMarble…)
    if looks_like_material(prefab) or cat == "Materials":
        if is_weapon_like(prefab):
            return "weapons", weapon_section(prefab)
        return "materials", material_section(prefab)

    if cat == "Weapons":
        return "weapons", weapon_section(prefab)
    if cat == "Armor":
        return "armor", armor_section(prefab)
    if cat == "Valuables":
        return "misc", "Treasure"
    if prefab.startswith(("THSword", "Dyrnwyn")):
        return "weapons", "Swords"
    if prefab.startswith("Trophy"):
        return "materials", "Boss & rare drops"
    return "misc", misc_section(prefab)


# Prioritized "Quick" picks for streamers
QUICK_PREFABS = [
    ("Greyling", "Starter mob — soft chaos"),
    ("Boar", "Meadows pest"),
    ("Skeleton", "Raid filler"),
    ("Neck", "Shore pest"),
    ("Wood", "Building basics"),
    ("Stone", "Building basics"),
    ("FineWood", "Quality builds"),
    ("RoundLog", "Core wood"),
    ("ElderBark", "Ancient bark"),
    ("Iron", "Mid-game metal"),
    ("Bronze", "Early metal"),
    ("Coal", "Smelting fuel"),
    ("Resin", "Torch fuel"),
    ("CookedMeat", "Quick food"),
    ("Honey", "Mead base"),
    ("MeadHealthMinor", "Heal up"),
    ("MeadStaminaMinor", "Stamina up"),
    ("ArrowFire", "Ranged spice"),
    ("MaceBronze", "Early smash"),
    ("MaceWood", "Starter club"),
    ("ShieldWood", "Starter block"),
    ("ShieldBronzeBuckler", "Bronze block"),
    ("Torch", "Light"),
]


def inject_food_aliases(items: list[dict]) -> list[dict]:
    """Ensure #boarmeat / #cookedboarmeat appear even if SoftRef id is RawMeat."""
    by = {i["prefab"]: i for i in items}
    extras = [
        ("RawMeat", "boarmeat", "#boarmeat", "Boar drop (RawMeat)"),
        ("CookedMeat", "cookedboarmeat", "#cookedboarmeat", "Cooked boar meat"),
    ]
    out = list(items)
    seen_alias = {str(i.get("alias") or "").lower() for i in items}
    for prefab, alias, cmd, _desc in extras:
        if prefab not in by or alias in seen_alias:
            continue
        donor = by[prefab]
        out.append(
            {
                **donor,
                "alias": alias,
                "command": cmd,
                "bareCommand": True,
                "category": "Food",
                "_displayPrefab": prefab,
            }
        )
        seen_alias.add(alias)
    return out


def build_store(data: dict) -> dict:
    creatures = data.get("creatures") or []
    items = [
        i
        for i in (data.get("items") or [])
        if i.get("bareCommand") and not should_skip_item(i["prefab"])
    ]
    items = inject_food_aliases(items)

    store: dict = {
        "meta": {
            "title": "Valheim Twitch Command Store",
            "subtitle": "Copy a #command · paste in Twitch chat · Heim-Heim",
            "prefix": "#",
            "theme": "blue",
        },
        "quick": [
            {
                "type": "help",
                "text": "Streamer favourites first. Full lists live in the other tabs. Materials default ×10 (e.g. #silver → 10, cost ×10) · override with #silver 50 · arrows default to 10 · stack-capped.",
            },
            {"type": "section", "title": "Chat basics"},
            {"name": "Visit", "cmd": "#visit", "desc": "Spawn your named Greyling"},
            {"name": "Follower ally", "cmd": "#f", "desc": "#f / #follower [creature] [stars] — ally (default Greyling)"},
            {"name": "Yeet", "cmd": "#yeet", "desc": "Launch the streamer (optional N/S/E/W)", "cost": 10, "prefab": "Yeet"},
            {"name": "Spawn (legacy)", "cmd": "#spawn Greyling", "desc": "Explicit spawn form"},
            {"name": "Give / item", "cmd": "#give Wood 50", "desc": "#give or #item · materials default ×10 · amount override OK · capped to stack"},
        ],
        "mobs": [],
        "weapons": [],
        "armor": [],
        "cosmetics": [],
        "food": [],
        "potions": [],
        "curses": [
            {
                "type": "help",
                "text": "Bad = mischief · Good = buffs. Costs shown on each card. Streamer can disable any curse in Heim-Heim >CURSES< (icon toggle) — no coins spent. #yeet accepts N/S/E/W. #feast = HP+stam burst (not Food Prep).",
            },
            {"type": "section", "title": "Bad"},
            {"name": "Yeet", "cmd": "#yeet", "prefab": "Yeet", "desc": "Launch player (optional N/S/E/W)", "cost": 10},
            {"name": "Mini", "cmd": "#mini", "prefab": "Mini", "desc": "Shrink the player for a while", "cost": 10},
            {"name": "Ragdoll", "cmd": "#ragdoll", "prefab": "Ragdoll", "desc": "Hard stagger + short push", "cost": 10},
            {"name": "Drunk", "cmd": "#drunk", "prefab": "Drunk", "desc": "Woozy turn/move for ~20s", "cost": 10},
            {"name": "Cold", "cmd": "#cold", "prefab": "Cold", "desc": "Cold + Freezing pressure", "cost": 10},
            {"name": "Wet", "cmd": "#wet", "prefab": "Wet", "desc": "Instant soak (Wet)", "cost": 10},
            {"name": "Smoked", "cmd": "#smoked", "prefab": "Smoked", "desc": "Mild poison smoke tick", "cost": 10},
            {"name": "Hungry", "cmd": "#hungry", "prefab": "Hungry", "desc": "Clear food timers", "cost": 10},
            {"name": "Tired", "cmd": "#tired", "prefab": "Tired", "desc": "Stamina crash + drain", "cost": 10},
            {"name": "Encumber", "cmd": "#encumber", "prefab": "Encumber", "desc": "Temporary −100 carry weight (~67s)", "cost": 10},
            {"name": "Butterfingers", "cmd": "#butterfingers", "prefab": "Butterfingers", "desc": "Fumble / unequip hands", "cost": 10},
            {"name": "Spin", "cmd": "#spin", "prefab": "Spin", "desc": "Wild yaw spin", "cost": 10},
            {"name": "Dark", "cmd": "#dark", "prefab": "Dark", "desc": "Forced dark environment", "cost": 10},
            {"name": "Bee", "cmd": "#bee", "prefab": "Bee", "desc": "Spawn a Deathsquito nearby", "cost": COIN_COSTS.get("Deathsquito", 17)},
            {"name": "Greyling gang", "cmd": "#greylinggang", "prefab": "GreylingGang", "desc": "Three Greylings on you", "cost": COIN_COSTS.get("Greyling", 5) * 3},
            {"name": "Troll toe", "cmd": "#trolltoe", "prefab": "TrollToe", "desc": "Knockback + oof", "cost": 10},
            {"name": "Silence", "cmd": "#silence", "prefab": "Silence", "desc": "Hands empty / panic", "cost": 10},
            {"name": "Magnet", "cmd": "#magnet", "prefab": "Magnet", "desc": "Yank hostiles toward player", "cost": 10},
            {"type": "section", "title": "Good"},
            {"name": "Health", "cmd": "#health", "prefab": "Health", "desc": "Health regen buff", "cost": 10},
            {"name": "Stamina", "cmd": "#stamina", "prefab": "Stamina", "desc": "Stamina regen buff", "cost": 10},
            {"name": "Sonic", "cmd": "#sonic", "prefab": "Sonic", "desc": "Speed buff (longer)", "cost": 10},
            {"name": "Mule", "cmd": "#mule", "prefab": "Mule", "desc": "Temporary +100 carry weight (~67s)", "cost": 10},
            {"name": "Shield", "cmd": "#shield", "prefab": "Shield", "desc": "Timed resist / absorb", "cost": 10},
            {"name": "Warm", "cmd": "#warm", "prefab": "Warm", "desc": "Frost/cold resist", "cost": 10},
            {"name": "Dry", "cmd": "#dry", "prefab": "Dry", "desc": "Clear Wet + stay dry", "cost": 10},
            {"name": "Feast", "cmd": "#feast", "prefab": "Feast", "desc": "Small HP + stamina burst (not Food Prep)", "cost": 10},
            {"name": "Iron skin", "cmd": "#ironskin", "prefab": "IronSkin", "desc": "High resist window", "cost": 10},
            {"name": "Eagle", "cmd": "#eagle", "prefab": "Eagle", "desc": "Jumpier for a minute", "cost": 10},
            {"name": "Night vision", "cmd": "#nightvision", "prefab": "NightVision", "desc": "Personal light", "cost": 10},
            {"name": "Rested", "cmd": "#rested", "prefab": "Rested", "desc": "Apply/extend Rested", "cost": 10},
            {"name": "XP", "cmd": "#xp", "prefab": "Xp", "desc": "Tiny random skill XP", "cost": 10},
            {"name": "Repair", "cmd": "#repair", "prefab": "Repair", "desc": "Nudge equipped durability", "cost": 10},
            {"name": "Cleanse", "cmd": "#cleanse", "prefab": "Cleanse", "desc": "Strip bad curse effects", "cost": 10},
            {"name": "Breeze", "cmd": "#breeze", "prefab": "Breeze", "desc": "Light speed + stam regen", "cost": 10},
            {"name": "Anchor", "cmd": "#anchor", "prefab": "Anchor", "desc": "Anti-stagger window", "cost": 10},
            {"name": "Honey", "cmd": "#honey", "prefab": "HoneyBuff", "desc": "Poison resist + gentle regen", "cost": 10},
            {"name": "Guardian", "cmd": "#guardian", "prefab": "Guardian", "desc": "2★ random skeleton ally", "cost": int(round(COIN_COSTS.get("Skeleton", 9) * 2.5))},
            {"type": "section", "title": "Followers"},
            {
                "name": "Follower",
                "cmd": "#f",
                "prefab": "Greyling",
                "desc": "#f / #follower [creature] [0|1|2] — ally at creature cost (default Greyling)",
                "cost": COIN_COSTS.get("Greyling", 5),
            },
        ],
        "materials": [],
        "misc": [],
    }

    # Quick entries
    by_prefab_c = {c["prefab"]: c for c in creatures}
    by_prefab_i = {i["prefab"]: i for i in items}
    store["quick"].append({"type": "section", "title": "Handy mobs"})
    for prefab, desc in QUICK_PREFABS:
        if prefab in by_prefab_c:
            c = by_prefab_c[prefab]
            store["quick"].append(
                entry(prefab, c.get("alias"), c.get("command"), desc)
            )
    store["quick"].append({"type": "section", "title": "Handy items"})
    for prefab, desc in QUICK_PREFABS:
        if prefab in by_prefab_i:
            i = by_prefab_i[prefab]
            store["quick"].append(
                entry(prefab, i.get("alias"), i.get("command"), desc)
            )

    # Mobs by biome (subtabs driven by section titles matching BIOME_ORDER)
    store["mobs"].append(
        {
            "type": "help",
            "text": "Pick a biome sub-tab. Bosses are separate. Bare #alias · optional ★ level (#boar 2). ★ costs: ★1 = base 🪙 · ★2 = ×1.75 · ★3 = ×2.5. Count is always 1 for now.",
        }
    )
    by_biome: dict[str, list] = defaultdict(list)
    for c in creatures:
        by_biome[c.get("category") or "Other"].append(c)
    for biome in BIOME_ORDER:
        if biome not in by_biome:
            continue
        store["mobs"].append({"type": "section", "title": biome})
        for c in sorted(by_biome[biome], key=lambda x: x["prefab"].lower()):
            store["mobs"].append(entry(c["prefab"], c.get("alias"), c.get("command")))
    for biome, lst in sorted(by_biome.items()):
        if biome in BIOME_ORDER:
            continue
        store["mobs"].append({"type": "section", "title": biome})
        for c in sorted(lst, key=lambda x: x["prefab"].lower()):
            store["mobs"].append(entry(c["prefab"], c.get("alias"), c.get("command")))

    # Items into tabs/sections
    buckets: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for it in items:
        tab, section = classify_item(it)
        buckets[tab][section].append(it)

    section_order = {
        "weapons": [
            "Swords",
            "Axes",
            "Maces & clubs",
            "Spears",
            "Knives",
            "Bows",
            "Arrows & bolts",
            "Shields",
            "Magic",
            "Fists",
            "Throwables",
            "Utility weapons",
            "Other weapons",
        ],
        "armor": list(TIER_ORDER),
        "cosmetics": ["Cosmetic armor"],
        "food": [
            "Feasts",
            "Raw ingredients",
            "Uncooked",
            "Cooked meals",
            "Prepared dishes",
            "Crops & forage",
        ],
        "potions": [
            "Meads",
            "Bases",
            "Wines",
            "Flasks & potions",
            "Other potions",
        ],
        "materials": [
            "Wood & plant",
            "Stone & crystal",
            "Metals",
            "Hides & scales",
            "Seeds",
            "Boss & rare drops",
            "Crafting parts",
        ],
        "misc": [
            "Light sources",
            "Accessories",
            "Fishing bait",
            "Treasure",
            "Trophies",
            "Utility & oddities",
        ],
    }

    # Tabs with progression tiers listed first, then by type/family
    tier_first_tabs = ("weapons", "food", "potions", "materials")

    for tab, order in section_order.items():
        help_text = {
            "weapons": "Gold row = tiers (T0–T7). Second row = weapon family. Catalog starts with tier sets.",
            "armor": "Unified tiers (T0–T7) — each T# holds the full armor sets for that step.",
            "cosmetics": "Hildir dresses/tunics/hats, Odin gear — vanity only. Single Cosmetic armor chip.",
            "food": "Gold row = tiers. Second row = feasts / raw / cooked / prepared / crops. Feasts are type-only (not under tiers).",
            "potions": "Gold row = tiers. Second row = meads / bases / wines. Catalog starts with tiers.",
            "materials": "Gold row = tiers. Second row = wood / metals / etc. Catalog starts with tiers.",
            "misc": "Lights (+fireworks), Accessories (+trinkets/mounts), Treasure (chests+valuables), bait — no Tools / molds chips.",
        }[tab]
        store[tab].append({"type": "help", "text": help_text})

        if tab in tier_first_tabs:
            tab_items: dict[str, dict] = {}
            for section, lst in buckets[tab].items():
                for it in lst:
                    tab_items[it["prefab"]] = it
            by_tier: dict[str, list] = defaultdict(list)
            for it in tab_items.values():
                # Feasts live only under the Feasts type section (not duplicated in tiers).
                if tab == "food" and is_feast_item(it["prefab"]):
                    continue
                by_tier[progression_tier(it["prefab"])].append(it)

            store[tab].append(
                {
                    "type": "help",
                    "text": "By tier — full sets for that progression step.",
                }
            )
            for tier in TIER_ORDER:
                lst = by_tier.get(tier) or []
                if not lst:
                    continue
                store[tab].append({"type": "section", "title": tier})
                for it in sorted(lst, key=lambda x: x["prefab"].lower()):
                    store[tab].append(
                        entry(it["prefab"], it.get("alias"), it.get("command"))
                    )

            store[tab].append(
                {
                    "type": "help",
                    "text": "By type — same items grouped by family / category.",
                }
            )

        seen = set()
        for section in order:
            lst = buckets[tab].get(section) or []
            if not lst:
                continue
            seen.add(section)
            store[tab].append({"type": "section", "title": section})
            for it in sorted(lst, key=lambda x: x["prefab"].lower()):
                store[tab].append(entry(it["prefab"], it.get("alias"), it.get("command")))
        for section, lst in sorted(buckets[tab].items()):
            if section in seen or not lst:
                continue
            # Skip bare tier titles already emitted above for tier_first tabs
            if tab in tier_first_tabs and section in TIER_ORDER:
                continue
            store[tab].append({"type": "section", "title": section})
            for it in sorted(lst, key=lambda x: x["prefab"].lower()):
                store[tab].append(entry(it["prefab"], it.get("alias"), it.get("command")))

    return store


def candidate_icon_names(prefab: str) -> list[str]:
    if prefab in ICON_OVERRIDES:
        return [ICON_OVERRIDES[prefab]]
    words = split_words(prefab)
    human = human_name(prefab)
    names = []
    # Direct
    names.append(prefab + ".png")
    names.append(human.replace(" ", "_") + ".png")
    names.append("_".join(w.capitalize() for w in words) + ".png")
    # Reordered weapon style already in human
    if words and words[0] in WEAPON_PREFIX:
        names.append("_".join(w.capitalize() for w in (words[1:] + words[:1])) + ".png")
    # ArmorBronzeChest → Bronze_Plate_Tunic style guesses
    if words and words[0] == "Armor":
        rest = words[1:]
        names.append("_".join(w.capitalize() for w in rest) + ".png")
        if rest and rest[-1] in {"Chest", "Body"}:
            names.append("_".join(w.capitalize() for w in rest[:-1] + ["Plate", "Tunic"]) + ".png")
            names.append("_".join(w.capitalize() for w in rest[:-1] + ["Cuirass"]) + ".png")
            names.append("_".join(w.capitalize() for w in rest[:-1] + ["Scale", "Mail"]) + ".png")
        if rest and rest[-1] in {"Legs", "Leggings"}:
            names.append("_".join(w.capitalize() for w in rest[:-1] + ["Greaves"]) + ".png")
            names.append("_".join(w.capitalize() for w in rest[:-1] + ["Plate", "Leggings"]) + ".png")
    # Dedupe preserve order
    out, seen = [], set()
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def http_get(url: str, timeout: float = 12) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            return data
    except Exception:
        return None


def opensearch_title(query: str) -> str | None:
    url = (
        WIKI_API
        + "?"
        + urllib.parse.urlencode(
            {"action": "opensearch", "search": query, "limit": 1, "format": "json"}
        )
    )
    data = http_get(url)
    if not data:
        return None
    try:
        arr = json.loads(data.decode("utf-8"))
        titles = arr[1] if isinstance(arr, list) and len(arr) > 1 else []
        return titles[0] if titles else None
    except Exception:
        return None


def fetch_icons(prefabs: list[str], limit: int = 400) -> dict[str, str]:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    if ICON_MAP.exists():
        try:
            mapping = json.loads(ICON_MAP.read_text())
        except Exception:
            mapping = {}

    fetched = 0
    for prefab in prefabs:
        if fetched >= limit:
            break
        dest = ICON_DIR / f"{prefab}.png"
        if dest.exists() and dest.stat().st_size > 100:
            mapping[prefab] = f"assets/icons/{prefab}.png"
            continue

        data = None
        # 1) candidates
        for name in candidate_icon_names(prefab):
            data = http_get(WIKI_IMG + urllib.parse.quote(name))
            if data and data[:8] == b"\x89PNG\r\n\x1a\n":
                break
            data = None
        # 2) opensearch → Title.png
        if data is None:
            title = opensearch_title(human_name(prefab))
            if title:
                guess = title.replace(" ", "_") + ".png"
                data = http_get(WIKI_IMG + urllib.parse.quote(guess))
                if data and data[:8] != b"\x89PNG\r\n\x1a\n":
                    data = None

        if data and data[:8] == b"\x89PNG\r\n\x1a\n":
            dest.write_bytes(data)
            mapping[prefab] = f"assets/icons/{prefab}.png"
            fetched += 1
            if fetched % 25 == 0:
                print(f"  icons fetched {fetched}…")
            time.sleep(0.05)
        else:
            mapping.pop(prefab, None)

    ICON_MAP.write_text(json.dumps(mapping, indent=2, sort_keys=True) + "\n")
    print(f"Icon map: {len(mapping)} / tried up to {limit} new this run (+cached)")
    return mapping


def write_js(store: dict) -> None:
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(store, indent=2, ensure_ascii=False)
    OUT_JS.write_text(
        "/** Valheim Heim-Heim #command store — generated by tools/build-store.py */\n"
        f"window.VALHEIM_TWITCH_STORE = {payload};\n"
    )
    # counts
    for k, v in store.items():
        if k == "meta":
            continue
        n = sum(1 for e in v if e.get("cmd"))
        print(f"  {k}: {n} commands")


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description="Build Valheim Twitch command store")
    ap.add_argument(
        "--no-icons",
        action="store_true",
        help="Skip wiki icon fetch (regenerate JS catalog only)",
    )
    args = ap.parse_args()

    global COIN_COSTS, DEFAULT_AMOUNTS, ECONOMY_TIERS, ECONOMY_COMMANDS, ECONOMY_ALIASES
    global ECONOMY_CATEGORIES, ECONOMY_SUBCATEGORIES, PACK_PRICE
    (
        COIN_COSTS,
        DEFAULT_AMOUNTS,
        ECONOMY_TIERS,
        ECONOMY_COMMANDS,
        ECONOMY_ALIASES,
        ECONOMY_CATEGORIES,
        ECONOMY_SUBCATEGORIES,
        PACK_PRICE,
    ) = load_economy_meta()
    print(
        f"Loaded {len(COIN_COSTS)} coin costs, {len(DEFAULT_AMOUNTS)} defaultAmounts, "
        f"{len(ECONOMY_TIERS)} tiers, {len(ECONOMY_COMMANDS)} commands, "
        f"{len(ECONOMY_CATEGORIES)} cats from {ECONOMY_CATALOG}"
    )

    data = json.loads(CATALOG.read_text())
    print("Building store from", CATALOG)
    store = build_store(data)
    store.setdefault("meta", {})["currency"] = "🪙"
    store["meta"]["economySource"] = str(ECONOMY_CATALOG)
    write_js(store)

    if args.no_icons:
        print("Skipping icon fetch (--no-icons)")
        return

    # Icons: all creatures + prioritized items + first N of each tab
    prefabs: list[str] = []
    for c in data.get("creatures") or []:
        prefabs.append(c["prefab"])
    for prefab, _ in QUICK_PREFABS:
        prefabs.append(prefab)
    for it in data.get("items") or []:
        if it.get("bareCommand"):
            prefabs.append(it["prefab"])
    # unique preserve order
    seen = set()
    ordered = []
    for p in prefabs:
        if p not in seen:
            seen.add(p)
            ordered.append(p)

    print("Fetching wiki icons (weirdgloop 64×64)…")
    # Prefer fetching icons for entries that actually appear in the store
    store_prefabs = []
    for key, rows in store.items():
        if key == "meta":
            continue
        for e in rows:
            if e.get("prefab"):
                store_prefabs.append(e["prefab"])
    seen2, prioritized = set(), []
    for p in store_prefabs + ordered:
        if p not in seen2:
            seen2.add(p)
            prioritized.append(p)
    fetch_icons(prioritized, limit=600)


if __name__ == "__main__":
    main()
