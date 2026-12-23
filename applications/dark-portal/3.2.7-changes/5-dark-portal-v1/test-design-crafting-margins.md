# Test design specification: crafting margins

Project: delphside/dark-portal#9 *#5 WP D Del 4 of 5: consumable recipes in the lowest price* · type of change: `functional` · route: `Production Release` · release: not yet set

## 1. Rules

Taken from the design documents at eb44f79 on `claude/project-thread-1l0wum`
(draft pull request delphside/dark-portal#92 *Design crafting margins*): the
whole of 5.2.9 and 5.2.10, and what `git diff origin/main...eb44f79 -- docs/`
adds to the others. The first version took them at e709543, and 11bc768 closed
KG25 to KG33 (part 10). A rule, condition, outcome or scenario marked *changed*,
after its ID, took a new meaning since; one marked *new* was added since.

The owner is asked to agree five of these in the week of 18 January 2027: the
wording of R4 and R5, the ranking (TR7), the loop rule (LO1), the inputs'
defaults (IN1) and the handling time (TR4). They are tested as the documents
state them.

Rules of delphside/dark-portal#8 *#5 WP C Del 3 of 5: cheap high-volume
consumables* that 5.2.9 reuses are cited by their ID in
[its specification](test-design-opportunity-screen.md): UP1 to UP6 (the usual
price and its rounding), OP3 (*high-volume*), CO2 (volatility) and CO3 (hourly
sales). Those of delphside/dark-portal#7 *#5 WP B Del 2 of 5: consumable
profiles*, the fill price (P3) and the default *N* (P4) among them, are in
[its own](test-design.md). No ID here is one of theirs, except R4, R5 and
R8, which are 5.1.0's.

Money is copper (5.4.5 *Types*). *N* is an item's default *N*, *U* its usual
price. *Low* and *high* are the two ends of a cost (VU1). A *batch* is the
product's *N*.

| ID | Rule | Source |
| --- | --- | --- |
| R4 | *changed*: the crafting margin, the product price less the auction cut less the material cost, is shown from the prices listed now (the product at the lowest, each material at its fill price) and from the usual price, side by side. | 5.1.0 R4 |
| R5 | *changed*: each item's cost is the lowest of vendor, auction and production, recursively through the recipes of the skill tiers the owner selects, less those set as not used; loops are cut. Gathering is shown apart, with its time. A vendor flag not known gives a range, and the owner is asked where it matters to a trade. | 5.1.0 R5 |
| R8 | Volume is shown beside each margin; time is a measure of its own, and the headline is profit per hour, read with volume. | 5.1.0 R8 |
| EX1 | *changed*: the add-on asks for the recipe of each ability number from 1. It asks all of 1 to 75,000, and then stops as soon as the 10,000 numbers just asked had no recipe, those up to 75,000 included. | 5.2.10 *The export from the game*; 5.4.1 *Crafting* |
| EX2 | It asks for the rank of each item number from 1 to 400,000. | same |
| EX3 | *changed*: it says how many recipes it found and in how many skill tiers, and reads a few numbers in each frame. The file names no character, realm or account. | 5.2.10 *The export from the game* |
| EX4 | *changed*: the file holds its format's number, the game's version and language, the time read, the number of recipes and the rank of each item that has one; and for each recipe its number and name, ability number, skill tier, kind, product (one item, or one for each rank, lowest first), least and most units, craft time, and slots with their units, whether each must be filled, and the items or the currencies it takes. | same |
| EX5 | *new*: the add-on gives the game the export only when it is whole, so leaving the game midway keeps the previous one. | same |
| IM1 | *changed*: `dp recipes` reads its standard input as data and runs nothing in it. It writes one recipes file and one ranks file, each named for the time the game was read, and renames the ranks file into place first. | 5.2.10 *Import a recipe export*; 5.4.2 *Owner* |
| IM2 | The latest export is the one used, whole. | same |
| IM3 | *changed*: a refused file changes nothing and exits `1`: `RECIPES_UNREADABLE` (not the add-on's, no recipes, more or fewer than the number it gives, or over 64 MB), `RECIPES_FORMAT_UNKNOWN`, `RECIPES_NOT_ENGLISH`, `RECIPES_NOT_NEWER` (read no later than the export in use), `RECIPES_AHEAD_OF_TIME` (read more than 1 hour after the host's clock) or `RECIPES_TOO_FEW` (under 50% of the recipes in use). A file with several faults gets the code of any one of them. | 5.2.10 *Import a recipe export*; 5.4.1 *Crafting* |
| IM4 | *changed*: the report gives the number of recipes and, for each skill tier, its ID, name and number of recipes. | 5.2.10 *Import a recipe export* |
| IM5 | *new*: `dp recipes --fewer` takes a file that `RECIPES_TOO_FEW` would refuse. | same |
| IN1 | There are six inputs, each with its default until set: `tier` `no`, `recipe` `yes`, `rank-made` the lowest, `reagent-rank` the cheapest of each slot, `gathering-rate` not gathered, `vendor-sells` unknown. | 5.2.10 *Set an input* |
| IN2 | *changed*: each command writes one file, so every earlier input is kept, and the latest `set_at` for an input and an ID wins. A command takes a later time than any held, so no two are of the same instant. | same; 5.4.2 *Reference* |
| IN3 | *changed*: `clear` returns an input to its default, and is always accepted. | 5.2.10 *Set an input* |
| IN4 | *changed*: the whole command is refused (`INPUT_REFUSED`, exit `1`) for a tier or recipe not in the export in use, so for any before the first export; a rank that the recipe does not make, or that no slot it must fill takes; or an item without item data. | same |
| IN5 | *changed*: a value of the wrong kind for its input is a usage error, exit `64`; a rank and a gathering rate are each a whole number from 1. | same |
| IN6 | *changed*: the next hourly run uses a new export or input. Both commands read only the owner's files and bronze, and take the VM-wide lock only to rename their files into place. | same |
| IN7 | *new*: an input whose tier or recipe has left the export is kept and has no effect until an export brings it back. A rank the recipe lacks counts as not set. | same |
| RB1 | *changed*: `dp items` also fetches the data of every item that a recipe of the export in use makes, or takes in a slot it must fill, and of the enchanting vellum, in the way it fetches the others. Until there is an export it fetches neither. | 5.2.10 *How an hourly run uses the recipes and inputs*; 5.2.1 *Item data* |
| RB2 | *changed*: `recipe`, `recipe_product`, `recipe_reagent`, `owner_input` and the three cost tables are rebuilt after the hours and the item table, in one transaction. A table that has not changed is left as it is. The item table's own rebuild reads the `vendor-sells` inputs. | 5.4.2 *Reference* |
| RB3 | *changed*: a slot that must be filled is a reagent, numbered from 1 in the game's order; an optional slot has no number. | 5.2.10 *How an hourly run uses the recipes and inputs* |
| RB4 | *changed*: a product's rank is its place in the recipe's list, and a reagent's is what the game says of the item; an item without either is rank 1. Several items of one slot can have the same rank. | same |
| RB5 | *changed*: an enchant's product at a rank is the item of its name that the game gives that rank, and each craft also takes one enchanting vellum (item 38682), in the slot after the last. `dp set` finds an enchant's ranks in the same way. | same; 5.4.1; 5.4.5 `slot` |
| RB6 | *changed*: an enchant with no such item, or with two at one rank, has no product and is in no trade. The run that first uses an export warns of them (`RECIPE_PRODUCT_UNKNOWN`), with their count and at most 5 names. | same |
| RB7 | *changed*: a failure while the reference and cost tables are rebuilt leaves both as the last run left them, and the next run tries again. | 5.2.10 *How an hourly run uses the recipes and inputs* |
| RB8 | *changed*: the owner's files survive a rebuild of the lake, are pushed to the bucket by `dp daily`, each once, and are kept indefinitely. One that cannot be read on the host is skipped, exit `3`. Their stale `*.tmp` files are swept. | 5.2.10; 5.4.2 *The bucket*; 5.2.8 |
| RB9 | *changed*: migration 8 adds the four reference tables, the three cost tables and `item.purchase_quantity`, which it sets to 1 in every row held. | 5.4.2 *Gold*, *Reference* |
| RB10 | *new*: two enchants with the name of one item are both read as making it. | 5.2.10 *How an hourly run uses the recipes and inputs* |
| RB11 | *new*: `purchase_quantity` is Blizzard's, and 1 where the body lacks it or has it as 0 or of another type. `ITEM_FIELD_MISSING` warns where it is missing or of another type, for new answers only. | 5.4.2 *Reference*; 5.2.5 |
| CB1 | *new*: a recipe is costable where it makes a product with a yield above 0, salvages nothing and needs no payment in a currency. A slot's `currencies` are the game's numbers for those it takes. | 5.2.9 *Terms*; 5.4.5 `costable`, `slots` |
| IC1 | *changed*: an item's cost for one unit is the lowest of its open sources. Vendor is open where the flag is yes and the purchase price is above 0; auction where the item has the basis's price; craft where an available, costable recipe makes it at the rank that recipe is set to make and each of its reagents has a cost. | 5.2.9 *What an item costs* |
| IC2 | The vendor's cost is the purchase price over the units it buys. | same |
| IC3 | Between equal costs the vendor comes first, then the auction house, then the recipe with the lowest ID. | same |
| IC4 | An item with no open source has no cost, and neither has a recipe that needs it. | same |
| IC5 | *changed*: a slot costs what the cheapest of its items does; ties go to the lowest rank, then the lowest item ID. Where the owner has chosen a rank the slot has, only its items of that rank count. Where none that counts has a cost, the slot has none. | same |
| IC6 | An optional reagent and its effect are left out. | same |
| IC7 | *changed*: each cost is held to two decimals, rounded half away from zero. Held costs are what sources are compared by and what is costed onward. | same |
| IC8 | The yield is the mean of the least and the most units. | 5.2.9 *Terms* |
| IC9 | A recipe is available where the owner has its tier and has not set it as not used. | 5.2.9 *What the costs are worked out from* |
| IC10 | *new*: `item_cost` has a row for each item that has a cost and that an available, costable recipe makes, at the rank it is set to make, or can take in a slot it must fill, at the reagent rank chosen where the slot has it: none for an item that only an optional slot takes, or at a rank not set. | 5.4.2 *Gold* |
| BA1 | On *now*, a reagent bought at auction costs its fill price at the latest hour at its own *N*, and the product sells for the lowest price listed. | 5.2.9 *Two bases* |
| BA2 | On *usual*, both are the usual price. | same |
| LO1 | A reagent in the same loop as the product costs what it costs to buy, from the vendor or the auction house. | 5.2.9 *Loops* |
| LO2 | The costs are the same whatever order the recipes are read in. | same |
| LO3 | *new*: a loop is a set of items each made, through any number of crafts, from each of the others; an item made from itself is a loop of one. It is found from the recipes and inputs alone, whatever the prices. The available, costable recipes count. Each links every item that a slot it must fill can take to the item it makes at the rank set; where the owner has chosen a rank a slot has, only the slot's items of that rank. | same |
| VU1 | While a flag is unknown, low takes the vendor's price as open and high as closed, through everything made from the item. Where the vendor is the only source there is no high cost. | 5.2.9 *While a vendor flag is unknown* |
| VU2 | *changed*: an item with no purchase price above 0 has no vendor source whatever its flag, so no low cost buys it from a vendor and it is never asked about. | follows from IC1 and VU4 |
| VU3 | Withdrawn: ranking on the high cost alone. TR12 and TR7 replace it. | |
| VU4 | *changed*: an item is a vendor question where its flag is unknown and the low cost of a listed trade, on either basis, buys it from a vendor; it *affects* that trade on that basis, whether or not the product has a price there. The row shows the item, its vendor price, the trades it affects and the margin range: the largest, over those trades and bases, of the batch times the high cost less the low. A range of 0 is left out. | 5.2.9 *While a vendor flag is unknown* |
| VU5 | *new*: first come the items that affect a trade with no high cost on the basis, with no margin range; then the largest range; then the lowest item ID. | same; 5.4.5 `margin_range` |
| TR1 | *changed*: a trade is one recipe crafted and its product sold. It is listed where the product is high-volume and its margin is above 0 on either basis, at low or high. The margin per unit, as rounded, decides. | 5.2.9 *Trades* |
| TR2 | The margin per unit is the product's price less the cut, less the cost of one by the trade's own recipe. | same |
| TR3 | The batch margin is the margin per unit times the batch. | same |
| TR4 | *changed*: the batch time is every craft in the batch, reagents' crafts included, at the craft time the game gives, plus the handling time (5 min) once. | same; 5.4.1 |
| TR5 | A batch that is not whole crafts counts the fraction, in cost and time. Only the `crafts` column rounds up. | 5.2.9 *Trades* |
| TR6 | Profit per hour is the batch margin over the batch time. | same |
| TR7 | *changed*: the ranking is, in order: trades with a high cost on *now* that cover at least one batch or buy nothing at auction, before the rest; the headline on *now*, highest first; the headline on *usual*; the lowest recipe ID. A trade without a headline comes after those with it. | same |
| TR8 | *changed*: each row shows the columns of 5.2.9's table, under 5.4.5's names and types, batch time in hours. | same; 5.4.2 *Views and macros*; 5.4.5 |
| TR9 | *changed*: batches covered is the units each fill price covers over the units a batch buys, for the reagent that runs out first, on *now* at high. It is null where nothing is bought at auction or there is no high cost on *now*. | 5.2.9 *Trades* |
| TR10 | Time to sell, in hours, is the units listed below *U* plus the batch, over the hourly sales. | same |
| TR11 | Sources are chosen on gold alone, whatever time they take. | same |
| TR12 | *new*: the headline on a basis is the lower of the profit per hour at low and at high. There is none where there is no high cost or the product has no price. With two flags or more unknown, an answer to one of them can bring the rate below the headline. | same |
| TR13 | *new*: each figure is worked out from the held costs and prices, and rounded once. | same; UP6 |
| TS1 | *changed*: `trade_steps(recipe, units)` lists what the units need on *now* at high: each item bought from a vendor, lowest item ID first; each bought at auction, the same; each recipe crafted, after every craft whose units it takes, the lowest recipe ID next where several could be, the trade's own last. One step for each item, and one for each recipe. | 5.2.9 *The steps of a trade* |
| TS2 | Gathering is shown beside a step that buys an item with a rate, as hours and gold saved per hour, and is never a source. | same |
| TS3 | *new*: a purchase shows its units and their cost, a craft its crafts, units and time; fractions are kept. Costs add up to the trade's but for the rounding of held costs, and times to the batch time less the handling time. | same; 5.4.5 |
| TS4 | *new*: `trade_steps` gives the steps of any recipe with a high cost on *now*, listed as a trade or not, and no rows for any other ID. *Units* is any whole number from 1; below 1 or not whole is an error. | same; 5.4.2 *Views and macros* |
| ML1 | *changed*: a recipe not learned, multicraft, resourcefulness, concentration, cooldowns, a change in haste and the deposit change no figure. | 5.2.9 *What the margin leaves out* |
| ST1 | *changed*: the measures are views and macros defined once, so `dp` over the lake and a client over the export show the same numbers. Each setting is read from its macro, `handling_seconds()` and the screen's among them. | 5.2.9 intro; 5.4.2 *Views and macros* |
| ST2 | *changed*: the cost tables hold the latest hour, in `hour`, the same in every row. `trade` and `trade_steps` have no rows where that is not the latest hour. | 5.4.2 *Gold*, *Views and macros* |
| ST3 | *changed*: `dp-run` needs no secret file for `recipes` and `set`, and passes its standard input to `recipes` only. Neither command requires the ad hoc settings. | 5.3.2 *`dp-run`'s exit statuses*; 5.3.7; 5.4.1 *Deployment settings* |
| ST4 | *new*: a `dp recipes` that ends with `75` is not started again: `dp-run` exits `75`, even where `current.env` names another image. `dp set` is started once more there, as other jobs are. | 5.3.2 *`dp-run`'s exit statuses*; 5.3.7 |
| ST5 | *new*: `dp recipes` and `dp set` check guard 1 at their rename, exit `75` at once, changing nothing, while a deploy changes the host or after a failed restore, and open no lake, so guard 2 does not concern them. | 5.3.7 |
| ST6 | *new*: `dp export` writes the seven tables of recipes, inputs and costs as files, each rewritten where the table differs from the file. | 5.4.2 *The export* |
| NB1 | *new*: the notebook reads the views from the export and shows the trades, the vendor questions and the steps of a chosen trade as tables. | 5.2.9 *Clients* |

### Checked for contradiction

- **X1, a headline and the ranking.** TR7's first test is about *now* alone, so
  a trade with no *now* headline, its product unlisted, can stand above one with
  a good headline that covers less than a batch. KT-R shows it. No
  contradiction.
- **X2, a failed rebuild and the trades.** RB7 keeps the cost tables and ST2
  hides them once a new hour is held, so the trades are empty until a rebuild
  succeeds. No contradiction.

## 2. Conditions, grouped into dimensions

Each dimension cites the rules it comes from. The first version's IDs are kept,
and a new value takes the next number. Settings are named at their values in
5.4.1.

- **KD1, the sweep** (EX1 to EX5; not complete): KD1.1 a recipe past 75,000,
  after 9,999 empty numbers · KD1.2 one after 10,000 · KD1.3 10,000 empty
  numbers inside 1 to 75,000 · KD1.4 item 400,000, and 400,001 · KD1.5 a least
  and a most that differ · KD1.6 *changed*: a slot that takes two currencies ·
  KD1.7 a slot of six items · KD1.8 an enchant with no product · KD1.9 *new*:
  the game left midway, with an earlier export held · KD1.10 *new*: an item with
  no rank · KD1.11 *new*: the last recipe at 65,000, so the sweep stops at
  75,000 · KD1.12 *new*: the last at 65,001, so it asks 75,001.
- **KD2, the file** (IM1 to IM5; not complete): KD2.1 good, the first import ·
  KD2.2 good, newer · KD2.3 another add-on's · KD2.4 *changed*: one recipe
  fewer, and one more, than the number it gives · KD2.5 exactly the longest ·
  KD2.6 one byte over · KD2.7 an unknown format · KD2.8 read at the same time as
  the one in use · KD2.9 older · KD2.10 exactly 50% of the recipes in use ·
  KD2.11 one recipe under · KD2.12 a Lua call in place of a value · KD2.13 a
  ranks file left by a run killed before its recipes file · KD2.14 *new*: no
  recipes, on the first import and on a later one · KD2.15 *new*: the language
  `enUS`, `enGB`, and another · KD2.16 *new*: read exactly 1 hour ahead of the
  host's clock · KD2.17 *new*: 1 second more · KD2.18 *new*: under 50% with
  `--fewer` · KD2.19 *new*: `--fewer` with each other fault · KD2.20 *new*: two
  faults at once.
- **KD3, an input's state** (complete; IN1 to IN3): KD3.1 never set · KD3.2 set
  · KD3.3 set twice · KD3.4 cleared · KD3.5 cleared, then set · KD3.6
  *changed*: a second command where the host's clock reads the same as, or
  earlier than, the latest time held.
- **KD4, a refused input** (IN3 to IN5; not complete): KD4.1 an unknown tier ·
  KD4.2 an unknown recipe · KD4.3 a rank the recipe does not make · KD4.4 a rank
  it does not take · KD4.5 an item with no data, a 404 on record included ·
  KD4.6 one bad ID among good ones · KD4.7 `maybe` for a yes or no input · KD4.8
  *new*: no export yet, for each input · KD4.9 *new*: a gathering rate of 0, of
  1 and of 1.5 · KD4.10 *new*: `clear` for an ID in no export, and before any
  export · KD4.11 *new*: an enchant's rank, with an item of its name at that
  rank and with none · KD4.12 *new*: a rank of 0 and of 1.5 · KD4.13 *new*: a
  reagent rank that only an optional slot takes.
- **KD5, availability** (complete; IC9): KD5.1 tier unset · KD5.2 tier `no` ·
  KD5.3 tier `yes`, recipe unset · KD5.4 tier `yes`, recipe `no` · KD5.5 tier
  `no`, recipe `yes` · KD5.6 *new*: tier `yes`, recipe `yes`.
- **KD6, slots and ranks** (RB3, RB4, IC5, IC6; not complete): KD6.1 one item ·
  KD6.2 two ranks · KD6.3 two items at the same rank · KD6.4 a rank chosen ·
  KD6.5 the chosen rank absent from one slot · KD6.6 equal costs, across ranks
  and within one · KD6.7 an optional slot between two that must be filled ·
  KD6.8 *changed*: moved to KD18 · KD6.9 an item with no rank · KD6.10 one item
  in two slots · KD6.11 *new*: the chosen rank with no price, another with one ·
  KD6.12 *new*: a product list whose order differs from the game's ranks, and
  one with no ranks given · KD6.13 *new*: a rank made that is not the lowest ·
  KD6.14 *new*: an item that no recipe takes or makes but in an optional slot,
  at a rank not set, or by a recipe that is not costable.
- **KD7, enchants** (RB5, RB6, RB10; not complete): KD7.1 one item at each rank
  · KD7.2 none · KD7.3 two at one rank · KD7.4 the vellum · KD7.5 more than 5
  with no product · KD7.6 a second run on the same export · KD7.7 *new*: a
  first run whose rebuild fails, then one that succeeds · KD7.8 *new*: two
  enchants with the name of one item · KD7.9 *new*: a name shorter than its
  item's.
- **KD8, the flag against the purchase price** (complete; IC1, IC2, VU1, VU2):
  flag yes (KD8.1), no (KD8.2) or unknown (KD8.3), each with a price above 0, 0
  or null; and a price above 0 for 1 unit (KD8.4) or 5 (KD8.5).
- **KD9, the auction price** (complete; BA1, BA2, IC4): KD9.1 a full fill ·
  KD9.2 fewer than *N* listed · KD9.3 none listed, with a usual price · KD9.4
  listed, with no usual price · KD9.5 neither.
- **KD10, the chain** (IC1, IC3, IC4, IC7; not complete): KD10.1 bought · KD10.2
  one level · KD10.3 two levels · KD10.4 an intermediate used on two branches ·
  KD10.5 a reagent without a cost · KD10.6 a tie of vendor and auction, of
  auction and craft, and of two recipes · KD10.7 a cost at half a hundredth ·
  KD10.8 two recipes for one item · KD10.9 *new*: a tie only once held.
- **KD11, loops** (LO1 to LO3; not complete): KD11.1 none · KD11.2 two items ·
  KD11.3 three items · KD11.4 fed from outside · KD11.5 a loop that gains units
  · KD11.6 an in-loop reagent that cannot be bought · KD11.7 broken by
  `recipe no` · KD11.8 *changed*: an item made from itself, the product among
  its own slot's items · KD11.9 the recipes in every order · KD11.10 *new*: a
  link by a recipe that is not costable · KD11.11 *new*: a link by a costable
  recipe with no cost · KD11.12 *new*: a link by an optional slot only ·
  KD11.13 *new*: a link by an item that is not the cheapest of its slot ·
  KD11.14 *new*: a link that the reagent rank removes · KD11.15 *new*: a link
  at a rank the recipe is not set to make.
- **KD12, unknown flags in a chain** (VU1, VU4, VU5; not complete): KD12.1 none
  · KD12.2 one, used at two levels · KD12.3 two, in separate trades · KD12.4 two
  in one intermediate · KD12.5 the vendor the only source · KD12.6 unknown, the
  vendor dearer than the auction house · KD12.7 *new*: the vendor's price equal
  to the auction price, a range of 0 · KD12.8 *new*: a high cost on *usual* and
  none on *now* · KD12.9 *new*: one item affecting a trade with a high cost and
  one without · KD12.10 *new*: two items with equal ranges · KD12.11 *new*: an
  item only an unlisted trade buys · KD12.12 *new*: a product with no price on
  *now*, where the range is the larger · KD12.13 *new*: one of two flags
  answered.
- **KD13, yield and batch** (IC8, TR5): KD13.1 fixed · KD13.2 least and most
  differ · KD13.3 whole crafts · KD13.4 a fraction.
- **KD14, the margin's sign** (complete; TR1, TR7): on each basis, above 0
  (KD14.1), exactly 0 (KD14.2), below 0 (KD14.3) or absent (KD14.4); and *new*,
  above 0 at low only (KD14.5), above 0 but rounded to 0.00 (KD14.6) and rounded
  up to 0.01 (KD14.7).
- **KD15, the product** (TR1, TR12): KD15.1 high-volume · KD15.2 one copper
  under · KD15.3 no usual price · KD15.4 none listed now.
- **KD16, the run** (RB2, RB7, ST2, ST6, IN7; not complete): KD16.1 no export
  ever · KD16.2 nothing changed · KD16.3 a new input and no new hour · KD16.4
  the rebuild fails with no new hour · KD16.5 a new export drops a recipe that
  has inputs · KD16.6 *new*: the rebuild fails with a new hour · KD16.7 *new*: a
  later export brings the recipe back · KD16.8 *new*: a new export without the
  rank set · KD16.9 *new*: a `vendor-sells` input alone changed.
- **KD17, steps** (TS1 to TS4; not complete): KD17.1 vendor, auction and craft
  together · KD17.2 an item both bought and crafted, by a loop · KD17.3 a
  gathering rate on a bought item · KD17.4 a rate on a crafted item · KD17.5 a
  rate on an item in no step · KD17.6 *new*: crafts whose order is not that of
  their IDs · KD17.7 *new*: one item bought at two levels, one recipe crafted
  for two others · KD17.8 *new*: units 1, 0, −1 and 1.5 · KD17.9 *new*: no high
  cost on *now* · KD17.10 *new*: a recipe with a high cost that is not listed ·
  KD17.11 *new*: an ID that is no recipe, and one of a recipe not available.
- **KD18, costable** (*new*; complete; CB1): KD18.1 an ordinary craft · KD18.2 a
  salvage · KD18.3 no product · KD18.4 least and most 0 · KD18.5 least 0 and
  most 1 · KD18.6 a currency slot that must be filled · KD18.7 an optional
  currency slot.
- **KD19, batches covered** (*new*; complete; TR7, TR9): KD19.1 above 1 · KD19.2
  exactly 1, where the units are a fraction of crafts · KD19.3 below 1 · KD19.4
  nothing bought at auction · KD19.5 no high cost on *now*.
- **KD20, the headline** (*new*; complete; TR12): KD20.1 lower at high · KD20.2
  lower at low · KD20.3 equal · KD20.4 no high cost · KD20.5 no price for the
  product.
- **KD21, an answer's purchase quantity** (*new*; complete; RB9, RB11): KD21.1 5
  · KD21.2 missing · KD21.3 0 · KD21.4 a string, a decimal or a negative number
  · KD21.5 an item held before migration 8.
- **KD22, the host** (*new*; not complete; ST3 to ST5, IN6, RB8): KD22.1 an
  `.env` with no secret file and no ad hoc settings · KD22.2 a deploy in
  progress, and a failed restore · KD22.3 the lock held past the lock wait ·
  KD22.4 `75` with another image named · KD22.5 a lake at another migration
  level · KD22.6 a run of the same command live · KD22.7 a `*.tmp` of a killed
  command, old and recent · KD22.8 an owner's file `dp daily` cannot read.

## 3. Outcomes

| ID | Outcome |
| --- | --- |
| KO1 | *changed*: the saved table (game stubbed) holds the expected recipes, ranks, count, language and fields, and no character, realm or account text. |
| KO2 | *changed*: `dp recipes` exits `0`, both files are in place, and its report lists the count and each tier's ID, name and count. |
| KO3 | *changed*: exit `1` with the named code, or for several faults the code of any one of them, and the `owner/` folder is byte for byte unchanged. |
| KO4 | *changed*: `dp set` exits `0` with one new file, its `set_at` later than any held, and every earlier file unchanged. After the next run `owner_input` holds the winning value, or no row after `clear`. |
| KO5 | `INPUT_REFUSED` exits `1`, or a usage error exits `64`, and no file is written. |
| KO6 | The reference tables equal the hand-written rows. |
| KO7 | *changed*: `item_cost`, `recipe_cost` and `recipe_input` equal the hand-computed cost, source, recipe and seconds, each with the latest hour and no other row. |
| KO8 | The item has no `item_cost` row, or the recipe no `recipe_cost` row, on that basis and side. |
| KO9 | *changed*: the trade is listed with the hand-computed columns, the headlines and batch hours among them. |
| KO10 | The trade is not listed. |
| KO11 | The rows are in the stated order. |
| KO12 | *changed*: `vendor_question` lists the item, its vendor price, trades and margin range (null where VU5 says), in order; or has no row for it. |
| KO13 | *changed*: `trade_steps` gives the hand-written rows in order. The seconds plus the handling time are the batch time, and the costs are within the rounding of the held costs of cost × units. |
| KO14 | *changed*: the run succeeds, with the recipe and cost tables and the trades empty, their export files holding columns and no rows, and every earlier table unchanged. `dp items` asks for no item but those new to the house. |
| KO15 | *changed*: `dp transform` fails with its error type's exit alone and `3` under `dp hourly` (5.2.1), the reference and cost tables equal the last run's, and the next run rebuilds them. |
| KO16 | *changed*: one warning with the count and 5 names on the run that first uses the export, and none on the next. |
| KO17 | The export gives row for row what the lake gives. |
| KO18 | *new*: each item a recipe makes, or takes in a slot it must fill, and the vellum, is asked for once; those left are fetched by the next run. An item only the rank list holds is not asked for. |
| KO19 | *new*: each owner's file is pushed once; a second `dp daily` pushes none of them. |
| KO20 | *new*: a table or export file that has not changed is not written. |
| KO21 | *new*: `trade`, `trade_steps` and `vendor_question` have no rows. |
| KO22 | *new*: `trade_steps` raises an error. |
| KO23 | *new*: exit `75`, and the `owner/` folder is unchanged. |
| KO24 | *new*: `dp-run` starts the container once, or twice, as ST4 says, and exits with the status it says. |
| KO25 | *new*: `item.purchase_quantity` is as RB11 says, with one `ITEM_FIELD_MISSING` for the new answers that lack it, or none. |
| KO26 | *new*: the previous export is still the one the game holds. |
| KO27 | *new*: migration 8 is recorded once, the new tables are empty, `purchase_quantity` is 1 in every row held, and everything else is unchanged. |
| KO28 | *new*: the notebook shows the three tables from the export. |
| KO29 | *new*: the old `*.tmp` is gone; the recent one and the owner's files stay. |
| KO30 | *new*: the owner judges what he sees, as UT1 to UT3 in part 8 say. |
| KO31 | *new*: the measured time, memory or comparison is within the bound that TT1 to TT4 in part 8 give. |
| KO32 | *new*: `trade_steps` has no rows. |

## 4. Matrix

**The vendor source, by flag and purchase price** (KD8)

| | above 0 | 0 | null |
| --- | --- | --- | --- |
| yes | open on both sides | closed | closed |
| no | closed | closed | closed |
| unknown | open at low, closed at high; may be asked | closed, never asked | closed, never asked |

**Listing a high-volume product, by its best margin on each basis** (KD14)

| | usual above 0 | usual 0 or below | usual absent |
| --- | --- | --- | --- |
| **now above 0** | listed | listed | listed |
| **now 0 or below** | listed | not listed | not listed |
| **now absent** | listed, with no *now* headline | not listed | not listed |

*Usual absent* means a reagent has no usual cost. A product with no usual price
cannot be high-volume, so it is never listed.

**The rank of a listed trade** (KD19 against KD20, on *now*). 1a comes first and
2b last. `n/a` cannot occur.

| | a headline | none, the product unlisted | none, no high cost |
| --- | --- | --- | --- |
| covers 1 batch or more | 1a | 1b | n/a |
| buys nothing at auction | 1a | 1b | n/a |
| covers less than 1 | 2a | 2b | n/a |
| no batches covered, as no high cost | n/a | n/a | 2b |

**Availability** (KD5): only tier `yes` with the recipe unset or `yes` is
available.

**A headline, by the two sides** (KD20)

| | a high cost | no high cost |
| --- | --- | --- |
| the product has a price | the lower of the two rates | none |
| the product has none | none | none |

## 5. Scenarios

| ID | Scenario | Conditions | Outcomes |
| --- | --- | --- | --- |
| KS1 | *changed*: the add-on against a stub of the game's functions, run whole and left midway | KD1 | KO1, KO26 |
| KS2 | *changed*: a first import, a newer one, and each accepted boundary | KD2.1, KD2.2, KD2.5, KD2.10, KD2.15 (`enUS`, `enGB`), KD2.16 | KO2 |
| KS3 | *changed*: each refused file, then a good one | KD2.3, KD2.4, KD2.6 to KD2.9, KD2.11, KD2.12, KD2.14, KD2.15 (another), KD2.17, KD2.20 | KO3, KO2 |
| KS4 | A killed import, then the same file again | KD2.13 | KO2 |
| KS5 | *changed*: one input through its life, the clock set back between two commands | KD3 | KO4 |
| KS6 | *changed*: refused inputs, then the corrected command | KD4.1 to KD4.7, KD4.9, KD4.11 to KD4.13 | KO5, KO4 |
| KS7 | *changed*: the reference tables from an export (KT-E, KT-K) | KD6, KD7.1, KD7.4, KD7.8, KD18.1 | KO6 |
| KS8 | *changed*: enchants with no product | KD7.2, KD7.3, KD7.5 to KD7.7, KD7.9 | KO6, KO10, KO16 |
| KS9 | *changed*: the item fetch for the recipes' items and the vellum | KD7.4, KD9.5, KD1.10 | KO18 |
| KS10 | Availability | KD5 | KO7, KO8 |
| KS11 | The vendor source | KD8, KD21.1 | KO7, KO8, KO12 |
| KS12 | Auction prices missing or short | KD9, KD10.5 | KO7, KO8 |
| KS13 | *changed*: chains, ties and rounding (KT-N) | KD10 | KO7, KO8 |
| KS14 | *changed*: ranks and several items in a slot, in the cost (KT-K) | KD6.2 to KD6.6, KD6.10, KD6.11, KD6.13, KD6.14 | KO7, KO8 |
| KS15 | *changed*: two levels with an unknown flag (KT-A) | KD12.2, KD10.3, KD10.4, KD20.1, KD13.1, KD13.3 | KO7, KO9, KO12 |
| KS16 | *changed*: several unknown flags (KT-F) | KD12.1, KD12.3 to KD12.6 | KO7, KO8, KO12 |
| KS17 | *changed*: loops (KT-L) | KD11 | KO7, KO8 |
| KS18 | A batch that is a fraction of crafts (KT-B) | KD13.2, KD13.4, KD20.3 | KO9, KO13 |
| KS19 | *changed*: listing | KD14, KD15 | KO9, KO10 |
| KS20 | *changed*: ranking, negatives and nulls included (KT-R) | KD14, KD19, KD20.4, KD20.5 | KO11 |
| KS21 | *changed*: batches covered and time to sell (KT-A, KT-C) | KD9.2, KD6.10, KD19.1 to KD19.3 | KO9 |
| KS22 | *changed*: gold alone decides the source, and the headline takes the slower side (KT-H) | KD20.2, KD12.13 | KO7, KO9 |
| KS23 | *changed*: steps and gathering (KT-A, KT-L) | KD17.1 to KD17.5 | KO13 |
| KS24 | No export | KD16.1 | KO14 |
| KS25 | *changed*: a rerun, a new input and a failure, with and without a new hour | KD16.2 to KD16.4, KD16.6, KD16.9 | KO20, KO7, KO15, KO21 |
| KS26 | *changed*: the owner's files pushed, and a lake rebuilt from them | KD3.3, KD16.2 | KO19, KO6, KO7 |
| KS27 | *changed*: migration 8 on a lake at migration 7 | KD21.5 | KO27, KO25 |
| KS28 | *changed*: the export against the lake | KD16.2, KD16.3 | KO17, KO20 |
| KS29 | *changed*: `dp-run` with both commands | KD22.1, KD22.4, KD22.6 | KO24, KO23 |
| KS30 | What the margin leaves out | KD5.4 | KO7, KO10 |
| KS31 | *changed*: [UT] the owner on E4, UT1 to UT3 | KD2.1, KD12.2, KD21.1, KD7.1, KD17.1 | KO30 |
| KS32 | *changed*: [TT] Claude on E5 and E6, TT1 to TT4 | KD16.1, KD16.3, KD21.5 | KO31, KO14 |
| KS33 | *new*: an export with under half the recipes, refused, then taken with `--fewer`; `--fewer` with each other fault | KD2.11, KD2.18, KD2.19 | KO3, KO2 |
| KS34 | *new*: each kind of recipe, costable or not | KD18 | KO6, KO8, KO10 |
| KS35 | *new*: before any export, each input set, then cleared | KD4.8, KD4.10 | KO5, KO4 |
| KS36 | *new*: the vendor questions' rows and order (KT-V) | KD12.5, KD12.7 to KD12.12 | KO12, KO11 |
| KS37 | *new*: the order and merging of steps, and their units (KT-S) | KD17.6 to KD17.11 | KO13, KO22, KO32 |
| KS38 | *new*: a recipe with inputs leaves the export and returns | KD16.5, KD16.7, KD16.8 | KO6, KO7, KO8 |
| KS39 | *new*: `purchase_quantity` from an answer | KD21.1 to KD21.4 | KO25 |
| KS40 | *new*: both commands while the host changes or the lock is held | KD22.2, KD22.3, KD22.5 | KO23, KO2, KO4 |
| KS41 | *new*: figures rounded once (KT-M) | KD10.7 | KO9 |
| KS42 | *new*: the daily run meets a stale file and one it cannot read | KD22.7, KD22.8 | KO29, KO19 |
| KS43 | *new*: the notebook over an export | KD16.2 | KO28 |

## 6. Refusals and successes

Each pair is one test, the refused case first.

| Refused or excluded | Then succeeds |
| --- | --- |
| KS3: each refused file | a good, newer file |
| KS3: a file with no recipes, as the first import | a good file |
| KS3: a file one recipe short of the number it gives | the whole file |
| KS3: read 1 hour and 1 second ahead of the host's clock | exactly 1 hour ahead (KS2) |
| KS3: one byte over the longest export | exactly the longest (KS2) |
| KS33: 4 recipes against 10 in use | 5 against 10 (KS2); or the 4 with `--fewer` |
| KS6: `rank-made 3` on a recipe of two ranks | `rank-made 2` |
| KS6: one bad ID among three, nothing written | the two good IDs |
| KS6: a rank or a gathering rate of 0, a usage error | 1 |
| KS6: a reagent rank only an optional slot takes | one that a slot it must fill takes |
| KS37: an ID that is no recipe, no rows | a costed recipe that is not listed, its steps |
| KS35: `tier yes` before the first export | the same command after it |
| KS35: an ID in no export | `clear` for the same ID |
| KS30: a recipe set `no`, no trade | `clear`: the trade returns |
| KS38: the recipe leaves the export, its input without effect | it returns: the input holds again |
| KS19: the product one copper under high-volume | at the least gold sold per hour |
| KS19: a margin of exactly 0, or rounded to 0.00, not listed | 0.01, listed |
| KS12: a reagent with no price, no cost | one unit listed, a cost |
| KS20: 0.99 of a batch covered, after the rest | exactly 1, among the first |
| KS37: units 0, an error | units 1, the steps |
| KS40: exit `75` during a deploy | the same command after it |

## 7. Coverage, both ways

| Rule | Scenarios |
| --- | --- |
| R4 | KS15, KS19, KS31; PD1 |
| R5 | KS15, KS17, KS31; PD2 |
| R8 | KS15, KS20, KS31; PD3 |
| EX1 | KS1, KS31 |
| EX2 | KS1 |
| EX3 | KS1, KS31 |
| EX4 | KS1 |
| EX5 | KS1 |
| IM1 | KS2, KS3, KS4 |
| IM2 | KS2, KS4, KS38 |
| IM3 | KS2, KS3, KS33 |
| IM4 | KS2, KS31 |
| IM5 | KS33 |
| IN1 | KS5, KS10 |
| IN2 | KS5, KS26 |
| IN3 | KS5, KS30, KS35 |
| IN4 | KS6, KS35 |
| IN5 | KS6 |
| IN6 | KS25, KS32, KS40 |
| IN7 | KS38 |
| RB1 | KS9, KS24, KS32 |
| RB2 | KS7, KS24, KS25, KS32 |
| RB3 | KS7 |
| RB4 | KS7, KS14 |
| RB5 | KS6, KS7, KS31 |
| RB6 | KS8 |
| RB7 | KS25 |
| RB8 | KS26, KS32, KS42 |
| RB9 | KS27, KS32 |
| RB10 | KS7 |
| RB11 | KS27, KS39 |
| CB1 | KS7, KS17, KS34 |
| IC1 | KS10, KS11, KS12, KS13, KS14, KS15, KS34 |
| IC2 | KS11, KS31, KS39 |
| IC3 | KS13, KS16 |
| IC4 | KS12, KS13, KS16 |
| IC5 | KS14 |
| IC6 | KS14, KS34 |
| IC7 | KS13 |
| IC8 | KS18 |
| IC9 | KS10, KS30 |
| IC10 | KS14, KS34 |
| BA1 | KS12, KS15 |
| BA2 | KS12, KS15 |
| LO1 | KS17, KS23 |
| LO2 | KS17 |
| LO3 | KS17 |
| VU1 | KS11, KS15, KS16, KS36 |
| VU2 | KS11 |
| VU3 | none, because it is withdrawn |
| VU4 | KS15, KS16, KS36 |
| VU5 | KS36 |
| TR1 | KS19 |
| TR2 | KS15, KS19 |
| TR3 | KS15, KS41 |
| TR4 | KS15 |
| TR5 | KS18 |
| TR6 | KS15, KS18 |
| TR7 | KS20 |
| TR8 | KS15, KS18, KS21 |
| TR9 | KS21 |
| TR10 | KS21 |
| TR11 | KS22 |
| TR12 | KS15, KS20, KS22 |
| TR13 | KS41 |
| TS1 | KS23, KS31, KS37 |
| TS2 | KS23 |
| TS3 | KS23, KS31, KS37 |
| TS4 | KS37 |
| ML1 | KS30 |
| ST1 | KS28 |
| ST2 | KS24, KS25, KS32 |
| ST3 | KS29, KS32 |
| ST4 | KS29 |
| ST5 | KS40 |
| ST6 | KS24, KS28 |
| NB1 | KS43 |

| Scenario | Rules |
| --- | --- |
| KS1 | EX1, EX2, EX3, EX4, EX5 |
| KS2 | IM1, IM2, IM3, IM4 |
| KS3 | IM1, IM3 |
| KS4 | IM1, IM2 |
| KS5 | IN1, IN2, IN3 |
| KS6 | IN4, IN5, RB5 |
| KS7 | RB2, RB3, RB4, RB5, RB10, CB1 |
| KS8 | RB6 |
| KS9 | RB1 |
| KS10 | IC1, IC9, IN1 |
| KS11 | IC1, IC2, VU1, VU2 |
| KS12 | IC1, IC4, BA1, BA2 |
| KS13 | IC1, IC3, IC4, IC7 |
| KS14 | IC1, IC5, IC6, IC10, RB4 |
| KS15 | R4, R5, R8, IC1, BA1, BA2, VU1, VU4, TR2, TR3, TR4, TR6, TR8, TR12 |
| KS16 | IC3, IC4, VU1, VU4 |
| KS17 | R5, LO1, LO2, LO3, CB1 |
| KS18 | IC8, TR5, TR6, TR8 |
| KS19 | R4, TR1, TR2 |
| KS20 | R8, TR7, TR12 |
| KS21 | TR8, TR9, TR10 |
| KS22 | TR11, TR12 |
| KS23 | TS1, TS2, TS3, LO1 |
| KS24 | RB1, RB2, ST2, ST6 |
| KS25 | IN6, RB2, RB7, ST2 |
| KS26 | RB8, IN2 |
| KS27 | RB9, RB11 |
| KS28 | ST1, ST6 |
| KS29 | ST3, ST4 |
| KS30 | ML1, IC9, IN3 |
| KS31 | R4, R5, R8, EX1, EX3, IM4, IC2, RB5, TS1, TS3 |
| KS32 | RB1, RB2, RB8, RB9, ST2, ST3, IN6 |
| KS33 | IM3, IM5 |
| KS34 | CB1, IC1, IC6, IC10 |
| KS35 | IN3, IN4 |
| KS36 | VU1, VU4, VU5 |
| KS37 | TS1, TS3, TS4 |
| KS38 | IN7, IM2 |
| KS39 | RB11, IC2 |
| KS40 | IN6, ST5 |
| KS41 | TR13, TR3 |
| KS42 | RB8 |
| KS43 | NB1 |

## 8. Approach

**The kinds of test** are those of [`test-design.md`](test-design.md)'s part 8:
**[AUTO]** component, integration and system tests; **[UT]** the owner's, on E4;
**[TT]** Claude's, on E5 or E6; **[PD]** on production. The automated tests run
in E3 once delphside/dark-portal#54 *#11 WP C Del 3 of 3: Build timer,
regression and ephemeral environments* builds it, and until then in CI on the
branch. E4, E5 and E6 are built.

**What runs, and where.**

- **[AUTO] unit, Rust:** the cost function (prices, recipes and inputs in, cost
  rows out) and the export reader. KS10 to KS17 and KS34 are mostly here.
- **[AUTO] unit, Lua:** the add-on under a plain Lua interpreter, with the
  game's functions stubbed (KS1).
- **[AUTO] component, SQL:** `trade`, `trade_steps` and `vendor_question` with
  the settings macros, over cost, reference and gold tables seeded directly, in
  an in-process DuckDB (KS15, KS16, KS18 to KS23, KS36, KS37, KS41).
- **[AUTO] integration:** `dp recipes`, `dp set`, `dp items`, `dp transform`,
  `dp export`, `dp daily` and `dp migrate` on a temporary data folder, against
  the Blizzard stub (KS2 to KS9, KS24 to KS28, KS30, KS33, KS35, KS38 to KS40,
  KS42). KS15's dataset also goes through them whole, once, from an export file
  to the trade, so that the cost function and the views meet.
- **[AUTO] bats:** `dp-run`, with `docker` a script (KS29).
- **[AUTO] notebook:** run over an export (KS43).

**What is real, and what is stubbed.** DuckDB, Parquet, the filesystem and the
lock file are real. The game, Blizzard, the clock and the bucket are stubbed.
No test runs the add-on in the game: UT1 does.

**How time is manipulated.** By the injected clock, for `set_at`, the host's
clock against the time an export was read, the lock wait and the age of a
`*.tmp` file. The latest hour is the latest held hour in the data.

**What state each test starts from.** An empty data folder with the migrations
applied, except KS27, which starts at migration 7, and KS40, which also runs
over a lake at another level.

**Settings** are read from their macros or their module, never from a literal,
and each boundary dataset is generated from them. The worked figures use the
values of 5.4.1: the cut 5%, the handling time 300 s. The small datasets (KT-C,
KT-E, KT-F, KT-P, KT-R, KT-S, KT-V) set `least_gold_per_hour()` to 1 copper, so
that each product is high-volume.

**Cross-check.** A property test over random small recipe sets asserts that low
is never above high where both exist, that shuffling the recipes changes
nothing, that no cost is above the item's price to buy, and that the headline is
never above the profit per hour on either side.

### The worked datasets

Every figure in these datasets was recomputed by a small script written from the
text of 5.2.9 and 5.2.10 at 1df2766, whose figures eb44f79 leaves as they were,
in exact fractions, but for those of time to sell and gathering and KT-V's rows,
which are worked by hand. The rules changed since the first version added the
headlines, the batch hours, the margin ranges, the steps' order, the ranking and
the datasets KT-C, KT-E, KT-K, KT-M, KT-N, KT-P, KT-R, KT-S and KT-V. The
figures of KT-A, KT-B, KT-H and KT-L that the first version gave came out the
same.

**KT-A, two levels with an unknown vendor flag on V.** The batch is 1,000 units,
sales are 1,000 an hour. V has the lower item ID of V and H.

| Item | Vendor | Auction, now | Auction, usual |
| --- | --- | --- | --- |
| V, flag unknown | 1,000 for 5 = 200.00 | 260.00 | 240.00 |
| H | none | 150.00 | 120.00 |
| I, by recipe 901: 2 V + 3 H make 2, in 4 s | none | 500.00 | 390.00 |
| P, by recipe 900: 1 I + 2 V make 1, in 10 s | none | lowest 1,100 | 1,200.00 |

| | now, low | now, high | usual, low | usual, high |
| --- | --- | --- | --- | --- |
| cost of I | 425.00 craft | 485.00 craft | 380.00 craft | 390.00 auction (craft is 420.00) |
| cost of P | 825.00 | 1,005.00 | 780.00 | 870.00 |
| margin per unit | 220.00 | 40.00 | 360.00 | 270.00 |
| batch margin | 220,000.00 | 40,000.00 | 360,000.00 | 270,000.00 |
| batch time | 12,300 s, 3.4167 h | 12,300 s, 3.4167 h | 12,300 s, 3.4167 h | 10,300 s, 2.8611 h |
| profit per hour | 64,390.24 | 11,707.32 | 105,365.85 | 94,368.93 |

- **Headlines:** 11,707.32 on *now*, 94,368.93 on *usual*.
- **Vendor question on V:** vendor price 200.00, trades [900], margin range
  180,000.00, the larger of 180,000.00 on *now* and 90,000.00 on *usual*. H is
  never asked about.
- **Steps for 1,000:** buy 3,000 V at auction for 780,000.00; buy 1,500 H at
  auction for 225,000.00; craft 901 500 times, making 1,000 I, in 2,000 s; craft
  900 1,000 times, in 10,000 s. The costs sum to 1,005,000.00.
- **Steps for 1:** 3 V for 780.00, 1.5 H for 225.00, 0.5 crafts of 901 in 2 s,
  1 of 900 in 10 s.
- **Batches covered:** with fill prices covering 6,000 V and 2,400 H, 2.0 and
  1.6, so 1.6. V's two levels count together.
- **Time to sell:** with 500 units listed below 1,200.00, 1.5 hours.
- **Gathering:** at 120 V an hour, V's step shows 25 hours and 31,200.00 saved
  per hour. A rate on I shows nothing, as I is crafted.

**KT-L, loops.** Every craft takes one of each reagent and makes one. Auction: A
100, B 130, X 60. Recipes: 910 A→B, 911 B→A, 912 X→A, 913 A+B→C.

| | A | B | C |
| --- | --- | --- | --- |
| all available | 60.00 by 912 | 100.00 by 910, buying A at 100 | 160.00 |
| 911 set to `no`, so no loop (KD11.7) | 60.00 | 60.00 | 120.00 |
| all available, 910 makes 2 (KD11.5) | 60.00 | 50.00 | 110.00 |
| 911 set to `no`, 910 makes 2 | 60.00 | 30.00 | 90.00 |
| A not listed (KD11.6) | 60.00 | 130.00 auction | 190.00 |
| 911 must also be paid in a currency (KD11.10) | 60.00 | 60.00 | 120.00 |
| 911 also takes Z, which has no cost (KD11.11) | 60.00 | 100.00 | 160.00 |
| 911 takes B in an optional slot only, and one X in one it must fill (KD11.12) | 60.00 | 60.00 | 120.00 |
| 911's slot takes B, or Q at 5,000 (KD11.13) | 60.00 | 100.00 | 160.00 |
| the same, Q at rank 2 and `reagent-rank 2` for 911 (KD11.14) | 60.00 | 60.00 | 120.00 |

- The figures are the same in every order of the recipes.
- In the first row `recipe_input` for 910 shows A at 100.00 from `auction`,
  while `item_cost` shows A at 60.00 from `craft`.
- The steps for 100 C in the first row: buy 100 A for 10,000.00 and 100 X for
  6,000.00; craft 910, 912, then 913, 100 times each. 910 comes before 912,
  because the A it takes is bought (KD17.2).
- **Three items** (KD11.3): 914 D→E, 915 E→F, 916 F→D, 917 X→D, with D 100, E
  90, F 200 and X 60 at auction. D is 60.00 by 917, E 90.00 from auction (914
  buys D at 100) and F 90.00 by 915.
- **An item made from itself** (KD11.8): 918 takes one of S1 or S2 and makes 2
  of S2, with S1 50 and S2 40 at auction. S2 is 20.00, buying S2 at 40. Where S1
  is also made of X at 10, S2 is 5.00: S1 is not in the loop and takes its own
  cost.
- **Another rank** (KD11.15): 911's products are G at rank 1 and A at rank 2.
  With no rank set it makes G, so there is no loop and B is 60.00. With
  `rank-made 2` it makes A, and B is 100.00.

**KT-B, a batch that is not whole crafts.** Recipe 920 takes 5 Q at 30.00 and
makes 1 to 4, a mean of 2.5, in 3 s. The batch is 1,001 and P sells at 1,000.

- The cost is 60.00 and the margin per unit 890.00, so the batch margin is
  890,890.00.
- The batch is 400.4 crafts, shown as 401. It takes 1,501.2 s, 0.417 h, and the
  profit per hour is 2,136,426.86.
- Its steps buy 2,002 Q for 60,060.00 and craft 400.4 times in 1,201.2 s.

**KT-C, exactly one batch covered.** The batch is 29, and a recipe takes 7 Q and
makes 3 to 4, so the batch buys 29 ÷ 3.5 × 7 = 58 Q exactly. With a fill price
covering 58, batches covered is 1 and the trade is among the first. In binary
fractions the same sum comes out a little above 58, so a test for *at least 1*
on it would put the trade last. With 57 covered, it is below 1.

**KT-E, an enchant.** Enchant 970 takes 2 dust at 50.00, in 5 s. Items 8101 and
8102 have its name, at ranks 1 and 2. The vellum is 20.00 and is slot 2.

- The product is 8101, or 8102 with `rank-made 2`. The cost is 120.00.
- The steps for 10 buy 20 dust for 1,000.00 and 10 vellums for 200.00, in item
  ID order, and craft for 50 s.
- `rank-made 3` is refused. A third item of the name at rank 2 leaves the
  enchant with no product at any rank.
- A second enchant of the same name makes 8101 too, and is a trade of its own.

**KT-F, two unknown flags in one intermediate.** P sells at 20.00 on both bases
and takes 1 I, by 925. I costs 10.00 at auction, or is made of 1 X + 1 Y, by
924. X and Y each cost 2.00 from a vendor or 8.00 at auction. Each craft takes
1 s, and the batch is 100.

| Flags | I, low | I, high | Profit per hour, low and high | Margin range | Asked |
| --- | --- | --- | --- | --- | --- |
| both unknown | 4.00 craft | 10.00 auction | 10,800.00 and 8,100.00 | 600.00 | X and Y, 600.00 each, trades [925] |
| X yes | 4.00 craft | 10.00 auction (craft ties at 2 + 8) | 10,800.00 and 8,100.00 | 600.00 | Y |
| X no | 10.00 auction (craft ties at 8 + 2) | 10.00 auction | 8,100.00 and 8,100.00 | 0.00 | none |

**KT-H, gold alone picks a slow source.** P, by 930 in 1 s, takes 1 I and sells
at 1,500. I costs 1,000 at auction, or is made from 1 V in 60 s. V costs 990
from a vendor, flag unknown, or 1,100 at auction. The batch is 1,000.

| | cost | batch margin | batch time | profit per hour |
| --- | --- | --- | --- | --- |
| high | 1,000.00 | 425,000.00 | 1,300 s | 1,176,923.08 |
| low | 990.00 | 435,000.00 | 61,300 s | 25,546.49 |

The headline is 25,546.49, the low side's. With V's flag set to yes it is the
same. With it set to no, it is 1,176,923.08.

With a second recipe for I, in 1 s from 1 Z (980 from a vendor, flag unknown, or
1,100 at auction), the headline is 696,521.74. With V's flag yes and Z's no it
is 25,546.49, below the headline shown before (KD12.13).

**KT-K, ranks and slots.** The recipe takes one of R1 (rank 1) or R2 (rank 2),
and one of S1 or S2, which the game gives no rank.

| Auction | No rank chosen | `reagent-rank 1` | `reagent-rank 2` |
| --- | --- | --- | --- |
| R1 12, R2 10, S1 5, S2 4 | 14.00 (R2, S2) | 16.00 (R1, S2) | 14.00 (R2, S2) |
| R1 unlisted, the rest the same | 14.00 (R2, S2) | none | 14.00 (R2, S2) |
| R1 10, R2 10, S1 4, S2 4 | 14.00 (R1, S1) | 14.00 (R1, S1) | 14.00 (R2, S1) |

**KT-M, figures rounded once.** On *usual*, recipe 921 takes 2 Q at 100.00 and
makes 3, in 3 s; P's usual price is 1,000.01 and the batch 1,000. The cost is
66.67. The margin per unit is 883.3395, held as 883.34, and the batch margin
883,339.50, not 883,340.00. The profit per hour is 2,446,170.92. With the same
prices on *now*, the steps buy 666.67 Q (its fraction kept) for 66,666.67, where
the cost times the batch is 66,670.00: the difference is the held cost's
rounding.

**KT-P, the rounded margin decides.** With *U* 1.11 and a cost of 1.05 the
margin per unit is 0.0045, held as 0.00: not listed, though a batch of 1,000
would earn 4.50. With *U* 1.10 and a cost of 1.04 it is 0.005, held as 0.01:
listed.

**KT-N, held costs go onward.** J is made 8 at a time from 1 Q at 1.00: 0.125,
held as 0.13. A product of 3 J costs 0.39, not 0.38. A vendor at 100 for 3 is
33.33 held, which ties with 33.33 at auction: the vendor is the source.

**KT-R, the ranking.** Every batch is 100 and takes 3,900 s, and no flag is
unknown but 1005's, so a headline is the margin per unit × 100 × 3,600 ÷ 3,900.
The rows are in the order expected.

| Recipe | Batches covered | Margin per unit, now and usual | Headline, now | Headline, usual | Why it stands there |
| --- | --- | --- | --- | --- | --- |
| 1003 | none, all from vendors | 185.00 and 90.00 | 17,076.92 | 8,307.69 | the highest of the first group |
| 1008 | 3 | 137.50 and 109.00 | 12,692.31 | 10,061.54 | ties on *now*, higher on *usual* |
| 1009 | 1 | 137.50 and 109.00 | 12,692.31 | 10,061.54 | ties on both, a higher ID |
| 1007 | 3 | 137.50 and 99.50 | 12,692.31 | 9,184.62 | lower on *usual*, though its ID is lower |
| 1001 | 1 | 90.00 and 90.00 | 8,307.69 | 8,307.69 | exactly one batch is enough |
| 1006 | 2 | −5.00 and 90.00 | −461.54 | 8,307.69 | a loss, before none |
| 1004 | 2 | none and 280.00 | none, unlisted | 25,846.15 | no *now* headline |
| 1011 | 2 | none and 185.00 | none, unlisted | 17,076.92 | the same, lower on *usual* |
| 1002 | 0.99 | 1,800.00 and 90.00 | 166,153.85 | 8,307.69 | the second group, whatever its headline |
| 1010 | 0.5 | −5.00 and 185.00 | −461.54 | 17,076.92 | a loss, in the second group |
| 1012 | 0.5 | none and 185.00 | none, unlisted | 17,076.92 | no *now* headline, in the second group |
| 1005 | none, no high cost | at low only | none | none | listed on its low cost alone |

**KT-S, the steps' order.** The trade 940 takes 1 each of J, K, M and U and
makes 1 P in 5 s. 950 makes K of 2 J and 1 Q in 2 s. 955 makes 2 M of 4 T in
6 s. 960 makes J of 1 T and 2 Q in 3 s. T is 8.00 and U 10.00 from a vendor,
flags yes, and Q is 20.00 at auction. T has a lower item ID than U. P sells at
1,000 and the batch is 100.

| Step | Action | Units | Cost | Crafts | Seconds |
| --- | --- | --- | --- | --- | --- |
| 1 | buy T from vendor | 500 | 4,000.00 | | |
| 2 | buy U from vendor | 100 | 1,000.00 | | |
| 3 | buy Q at auction | 700 | 14,000.00 | | |
| 4 | craft 955 | 100 M | | 50 | 300 |
| 5 | craft 960 | 300 J | | 300 | 900 |
| 6 | craft 950 | 100 K | | 100 | 200 |
| 7 | craft 940 | 100 P | | 100 | 500 |

The cost of one is 190.00, the batch time 2,200 s and the profit per hour
124,363.64. With a fill price covering 900 Q, batches covered is 9 ÷ 7.

**KT-V, the vendor questions.** KT-A and KT-F together, with these recipes, each
taking 1 unit of one item. Every flag is unknown, and 926 to 928 earn a margin
at their low cost:

- 926 takes 1 W, which costs 50 from a vendor and has no auction price on
  either basis;
- 927 takes 1 Y2, which costs 100 from a vendor and 100.00 at auction, so its
  range is 0;
- 928 takes 1 W2, which has a usual price and none listed now, so it has no high
  cost on *now*;
- 929 takes 1 Y3 and makes a loss at low and high, so it is not listed;
- 934 takes 1 Y4, which costs 10 from a vendor and at auction 30.00 now and
  15.00 usually; its product is not listed now and earns a margin on *usual*,
  and its batch is 100. Its range is 2,000.00, from *now*, not 500.00.

The rows are W and W2 (null, in item ID order), V (180,000.00), Y4 (2,000.00),
then X and Y (600.00 each, in item ID order). Y2 and Y3 have none. Where a
further listed trade takes 1 V and 1 W, V's range is null as well, and it joins
W and W2 in item ID order. X has a lower item ID than Y.

### The tests by hand

**[UT] on E4**, the owner's moves, as the boxes of
delphside/dark-portal#9 have them. Before them, E4 has collected prices for 72
hours, as without them no item has a usual price and nothing is listed.

- UT1: install the add-on from the branch, run `/dpexport`, import the file with
  `dp recipes` and set your skill tiers with `dp set`. It passes where the
  report's recipes and tiers are what the add-on said and the owner knows, and
  the game stayed responsive.
- UT2: after the next hourly run, read the trades and check two, an ordinary
  craft and a Midnight enchant: the reagents, quantities and prices against the
  game within the hour. For the enchant, its item is on the auction house under
  that name and rank, and one vellum is in its steps. Answer one vendor question
  with `dp set`, for an item sold several at a time, and check its vendor price
  against the vendor.
- UT3: make a few crafts of a trade the owner's character can make, by
  `trade_steps` for those units, and compare the time taken with the steps'
  time.

**[TT]**, Claude's moves, from the local session:

- TT1 (E5): with every skill tier available, each hourly run stays inside the
  hourly processing bound (5 min) and the job's memory limit (1 GB); the time
  the cost step and the export add is reported.
- TT2 (E5): the first item fetch after an import ends by its deadline, one lock
  wait before the next hourly run starts.
- TT3 (E6): deploy from production's level. Migration 8 is applied once, and
  with no export imported the hourly run is unchanged and the trades are empty.
  Then one `dp-run recipes` and one `dp-run set` take effect at the next hourly
  run.
- TT4 (E6): a lake rebuilt from bronze and the owner's files, restored from the
  bucket's copy, has the same recipes, inputs and costs on *now*. The costs on
  *usual* are compared once the 14-day window has passed migration 7, because a
  rebuild fills hours that the live lake holds as null.

**[PD]**, one for each row of the issue's post-deployment checks: PD1 (R4), a
margin on both bases, and a sample the owner judges against the profiles; PD2
(R5), three trades' steps use the cheapest sources, and a flag set by `dp set`
changes the next hour's cost and is in the bucket the next day; PD3 (R8), the
trades ranked by profit per hour with hourly sales beside it, judged after two
weeks of use.

## 9. Test names

All of these are **[AUTO]**.

### The add-on (Lua)

- `export_stops_after_ten_thousand_empty_numbers`
- `export_does_not_stop_in_a_gap_among_the_numbers_always_asked`
- `export_stops_at_the_last_number_always_asked_after_an_empty_run`
- `export_asks_the_rank_of_every_item_to_the_last`
- `export_holds_the_count_language_and_every_currency_of_a_slot`
- `export_names_no_character_realm_or_account`
- `export_left_midway_keeps_the_previous_one`

### The export reader

- `reader_runs_nothing_in_the_file`
- `reader_refuses_a_file_whose_recipes_are_not_the_number_it_gives`
- `reader_refuses_a_file_with_no_recipes`
- `reader_takes_a_file_of_exactly_the_longest_and_refuses_one_byte_more`

### The cost function

- `cost_is_the_lowest_open_source`
- `equal_costs_take_vendor_then_auction_then_lowest_recipe`
- `sources_are_compared_by_their_held_costs`
- `vendor_price_is_divided_by_the_units_it_buys`
- `vendor_is_closed_where_the_purchase_price_is_zero_or_absent`
- `recipe_with_a_reagent_without_a_cost_has_none`
- `only_an_available_recipe_is_a_source`
- `recipe_makes_only_the_rank_it_is_set_to_make`
- `slot_takes_its_cheapest_item_then_lowest_rank_then_lowest_id`
- `chosen_rank_leaves_only_its_items_in_a_slot_that_has_it`
- `chosen_rank_without_a_price_gives_no_cost`
- `optional_reagent_is_left_out`
- `cost_is_held_to_two_decimals_and_used_held`
- `yield_is_the_mean_of_least_and_most`
- `recipe_paid_in_a_currency_is_not_costable`
- `optional_currency_slot_leaves_a_recipe_costable`
- `salvage_no_product_or_no_yield_is_not_costable`
- `reagent_in_the_products_loop_is_bought`
- `item_made_from_itself_is_a_loop`
- `loop_counts_a_recipe_that_has_no_cost`
- `loop_leaves_out_a_recipe_that_is_not_costable`
- `loop_leaves_out_optional_slots`
- `loop_counts_only_the_ranks_made_and_taken`
- `costs_do_not_depend_on_recipe_order`
- `breaking_a_loop_by_an_input_changes_the_costs`
- `unknown_flag_gives_a_low_and_a_high_cost_through_two_levels`
- `vendor_as_only_source_has_no_high_cost`
- `low_cost_never_exceeds_high_cost`
- `source_is_chosen_on_gold_not_time`
- `item_cost_holds_only_items_the_counted_recipes_make_or_take`

### Trades

- `trade_is_listed_on_either_basis_at_either_side`
- `trade_at_zero_margin_is_not_listed`
- `trade_is_listed_by_its_rounded_margin_per_unit`
- `trade_of_a_product_under_high_volume_is_not_listed`
- `trade_uses_its_own_recipes_cost_where_buying_is_cheaper`
- `headline_is_the_lower_of_the_two_rates`
- `headline_is_none_without_a_high_cost_or_a_price`
- `one_answer_of_two_can_bring_the_rate_below_the_headline`
- `trades_covering_less_than_a_batch_rank_after_the_rest`
- `trade_buying_nothing_at_auction_ranks_with_those_covered`
- `trade_covering_exactly_a_batch_of_fractional_crafts_ranks_first`
- `trades_rank_on_now_then_usual_then_recipe`
- `negative_headline_ranks_below_positive_and_above_none`
- `fractional_crafts_count_in_cost_and_time`
- `batch_margin_is_not_worked_out_from_the_held_unit_margin`
- `batches_covered_is_the_reagent_that_runs_out_first`
- `batches_covered_adds_an_item_bought_at_two_levels`
- `time_to_sell_adds_the_batch_to_the_units_below_the_usual_price`
- `trades_are_empty_where_the_costs_are_of_an_earlier_hour`

### Vendor questions

- `vendor_question_lists_only_flags_a_listed_trades_low_cost_uses`
- `vendor_question_shows_the_largest_range_of_the_trades_it_affects`
- `vendor_question_puts_trades_without_a_high_cost_first`
- `vendor_question_leaves_out_a_range_of_zero`
- `vendor_question_orders_equal_ranges_by_item`
- `vendor_question_counts_a_basis_where_the_product_has_no_price`

### Steps

- `steps_buy_from_vendors_then_at_auction_then_craft`
- `steps_craft_each_recipe_after_those_whose_units_it_takes`
- `steps_merge_an_item_or_recipe_used_at_two_levels`
- `steps_sum_to_the_batch_cost_and_time`
- `steps_keep_fractions_for_one_unit`
- `steps_refuse_units_below_one_or_not_whole`
- `steps_are_empty_without_a_high_cost_now`
- `steps_are_given_for_a_costed_recipe_that_is_not_listed`
- `steps_are_empty_for_an_id_that_is_no_recipe`
- `gathering_is_beside_a_purchase_and_never_a_source`

### Importing and setting

- `recipes_refusal_changes_nothing` (once for each code)
- `recipes_takes_exactly_half_of_those_in_use`
- `recipes_gives_a_file_with_two_faults_the_code_of_one`
- `recipes_fewer_takes_a_small_export_and_no_other_fault`
- `recipes_takes_an_export_an_hour_ahead_and_refuses_one_later`
- `recipes_takes_british_and_american_english_only`
- `recipes_reports_each_tier_with_its_id_and_count`
- `recipes_succeeds_after_a_run_killed_between_its_two_files`
- `set_refuses_the_whole_command_for_one_bad_id`
- `set_refuses_a_tier_before_the_first_export`
- `set_accepts_clear_for_an_id_in_no_export`
- `set_takes_a_rank_and_a_gathering_rate_from_one`
- `set_refuses_a_rank_only_an_optional_slot_takes`
- `set_checks_an_enchants_rank_by_its_items`
- `set_takes_a_time_later_than_any_held`
- `latest_input_wins_and_clear_unsets_it`
- `input_of_a_recipe_that_left_the_export_holds_again_on_its_return`
- `rank_the_new_export_lacks_counts_as_not_set`
- `recipes_and_set_change_nothing_while_the_host_changes`
- `recipes_and_set_open_no_lake`

### The hourly and daily runs

- `next_run_uses_an_input_with_no_new_hour`
- `run_with_nothing_new_writes_no_table_and_no_file`
- `product_rank_is_its_place_in_the_list`
- `reagents_are_numbered_without_the_optional_slots`
- `enchant_product_is_the_item_of_its_name_and_rank`
- `enchant_takes_one_vellum_in_the_slot_after_the_last`
- `enchant_with_two_items_at_one_rank_has_no_product`
- `unknown_enchant_products_warn_on_the_first_run_of_an_export`
- `items_only_recipes_make_or_take_and_the_vellum_are_fetched`
- `items_of_the_rank_list_alone_are_not_fetched`
- `no_recipe_item_or_vellum_is_fetched_before_the_first_export`
- `purchase_quantity_defaults_to_one_and_warns_where_missing`
- `run_without_an_export_is_unchanged_with_no_trades`
- `failed_rebuild_leaves_the_last_tables_and_the_next_run_recovers`
- `migration_8_is_applied_once_with_quantities_of_one`
- `owner_files_are_pushed_once`
- `daily_skips_an_owner_file_it_cannot_read`
- `daily_sweeps_stale_temporary_owner_files`
- `rebuild_from_bronze_and_owner_files_gives_the_same_costs`
- `export_gives_the_same_trades_as_the_lake`

### `dp-run` (bats)

- `dp-run gives recipes its standard input and set none`
- `dp-run needs no secret for recipes and set`
- `dp-run does not start recipes again after a 75 on another image`
- `dp-run starts set once more after a 75 on another image`

### The notebook

- `notebook_shows_trades_questions_and_steps`

## 10. Gaps

The first version's 24 gaps, each with how the design settled it and the rule
that now states it. All are closed.

- KG1, the margin change of a vendor question: a margin range, what all of a
  trade's unknown flags together move (VU4).
- KG2, an unknown flag flattering a trade: the headline is the lower of the two
  rates (TR12, KT-H).
- KG3, the loop rule against R5's *lowest*: kept, with the margin it understates
  listed among what is left out (LO1, KT-L).
- KG4, which crafts make a loop: the available, costable recipes, at the ranks
  made and taken, slots that must be filled only; an item made from itself is
  one (LO3).
- KG5, what is rounded and when: held costs are compared and used, and each
  figure is rounded once (IC7, TR13, KT-M).
- KG6, a price that covers less than the batch: such trades rank after the rest
  (TR7, TR9).
- KG7, costs and prices of different hours: one transaction, an `hour` on the
  cost tables and no trades where it is not the latest (RB2, ST2).
- KG8, R5's profession and character levels: R5 now names the skill tiers and
  the recipes set as not used (R5, ML1).
- KG9, R4's lowest price for both sides: R4 now has each material at its fill
  price (R4, BA1).
- KG10, a product's rank: its place in the recipe's list (RB4).
- KG11, salvage, no product and a yield of 0: not costable, with no warning but
  an enchant's (CB1, RB6).
- KG12, a chosen rank with no price: the slot has no cost (IC5, KT-K).
- KG13, an input whose recipe or rank leaves the export: kept without effect,
  and `clear` is always accepted (IN3, IN7).
- KG14, two inputs of one instant: each command takes a later time than any held
  (IN2).
- KG15, an empty first export, a clock ahead and a real drop: refused, refused
  past the allowance, and taken with `--fewer` (IM3, IM5).
- KG16, a sweep stopped midway: the add-on hands over a whole export only, and
  the file gives its number of recipes (EX5, IM3).
- KG17, the game's language: in the file, and any but English is refused (EX4,
  IM3).
- KG18, `rank-made` on an enchant: checked by the same name and rank rule (RB5).
- KG19, the vellum's data and the warning: the vellum is fetched, and the run
  that first uses an export warns (RB1, RB6).
- KG20, the steps' five points: fractions kept, no cost on a craft, none without
  a high cost, handling no step, and an error below 1 (TS1, TS3, TS4).
- KG21, `dp set` with no export or a rate of 0: refused, and a usage error (IN4,
  IN5).
- KG22, a vendor question of 0, or with and without a high cost: left out, and
  first with no range (VU4, VU5).
- KG23, the missing or conflicting text: a *Clients* section, batch time in
  hours in both documents, and the item table reading the inputs' files (NB1,
  TR8, RB2).
- KG24, a rebuilt lake on *usual*: compared once the window has passed migration
  7 (TT4).

The gaps of the version at 1df2766, closed at 11bc768:

- KG25, whether the held or the exact margin lists a trade: the margin per unit,
  as rounded (TR1, KT-P).
- KG26, what `dp items` fetches: the items a recipe makes or takes and the
  vellum, and neither before the first export (RB1).
- KG27, where the sweep stops: at 75,000 where the 10,000 numbers up to it had
  no recipe (EX1, KD1.11, KD1.12).
- KG28, a rank of 0 and one of an optional slot: a usage error, and refused
  (IN4, IN5).
- KG29, a file with several faults: the code of any one of them (IM3).
- KG30, a product with no price on a basis: the item affects the trade there all
  the same (VU4, KT-V).
- KG31, the steps of a recipe that is not listed, and of an ID that is no
  recipe: its steps where it has a high cost on *now*, and no rows (TS4).
- KG32, an answer that brings the rate below the headline: stated as possible
  with two flags or more unknown (TR12, KT-H).
- KG33, which rows `item_cost` has: those of the items that the recipes counted
  for loops make or take (IC10).

The gaps open now:

| Gap | What would make the missing test fail | What it would take to close it | Why it is acceptable for now |
| --- | --- | --- | --- |
| KG34 No automated test runs the add-on in the game. | a patch that changes the game's functions | nothing available: the game cannot run in CI | UT1 runs it, and `dp recipes` refuses a poor file |
| KG35 Three things only the game shows are unproven: the item ranks, the order of a product's list, and that item 38682 is the enchanting vellum. | an enchant with no product, or a product at the wrong rank | the build's first step proves them in the game | nothing is built on them before that step |
| KG36 E3 is not built (delphside/dark-portal#54). | the automated tests have no regression environment of their own to run in | delphside/dark-portal#54 *#11 WP C Del 3 of 3: Build timer, regression and ephemeral environments* lands | they run in CI on the branch until then, as delphside/dark-portal#9's body says |
