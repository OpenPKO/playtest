-- NPCs in Argent City that sell item mall goods for gold, at the prices of ItemInfo.txt.
-- The item lists come from script/shop, which loads after the addons, so only the talk functions read them.
-- Not sold: goods that have no gold price but change gameplay (mounts, marriage fruits, Summon Scroll - Aries) and
-- goods that the OpenPKO client cannot use yet (hairstyle books, apparel fusion items, coral batteries).

local PAGE_SIZE = 120	-- SendTradePage cuts a longer page

local WEAPON_TABS = {'Single-Handed', 'Greatsword', 'Firearm', 'Bow', 'Staff', 'Dagger'}

local function mallItems(category, tabs)
	local ids, seen = {}, {}
	for _, tab in ipairs(tabs) do
		for _, pack in ipairs(IGS.Category[category][tab].Packs) do
			for _, item in ipairs(IGS.Packs[pack].Items) do
				local id = type(item) == 'table' and item.ID or item
				if not seen[id] then
					seen[id] = true
					ids[#ids + 1] = id
				end
			end
		end
	end
	return ids
end

local function sell(ids)
	for _, id in ipairs(ids) do
		Other(id)
	end
end

local function sellOutfits(ids)
	for i, id in ipairs(ids) do
		if i <= PAGE_SIZE then
			Defence(id)
		else
			Other(id)
		end
	end
end

local function openShop(talk)
	Talk(1, talk)
	Text(1, "Trade", BuyPage)
	Text(1, "Nothing...", CloseTalk)
	InitTrade()
end

local function openClassShop(talk, class)
	openShop(talk)
	sellOutfits(mallItems('Apparels', {class}))
	sell(mallItems('Miscellaneous', {'Wings', 'Effect'}))
end

function mall_fairy()
	openShop("Pip: Eggs, fruits, rations and skill books. Everything your fairy needs!")
	sell(mallItems('Fairy', {'Eggs', 'Rations', 'Fruits', 'Skills'}))
end

function mall_supplies()
	openShop("Quill: Amplifiers, forging goods, passes and bigger bags. What do you need?")
	sell(mallItems('Leveling', {'Leveling'}))
	sell(mallItems('Forging', {'Forging'}))
	sell(mallItems('Tickets', {'Common'}))
	sell({3088, 3089, 3090, 3091, 3092, 3093})	-- Inventory slots
	sell({996, 997})							-- Skill and stat reset
	sell({207, 208})							-- Gold axe and pickaxe
	sell(mallItems('Miscellaneous', {'Materials'}))
end

function mall_apparel()
	openShop("Dorian: Outfits that anyone can wear, and new looks for your weapon.")
	for _, id in ipairs(mallItems('Apparels', WEAPON_TABS)) do
		Weapon(id)
	end
	sellOutfits(mallItems('Apparels', {'Universal'}))
end

function mall_lance()
	openClassShop("Edmund: I dress Lance, and only Lance.", 'Lance')
end

function mall_carsise()
	openClassShop("Bruna: I dress Carsise, and only Carsise.", 'Carsise')
end

function mall_phyllis()
	openClassShop("Celeste: I dress Phyllis, and only Phyllis.", 'Phyllis')
end

function mall_ami()
	openClassShop("Mimi: I dress Ami, and only Ami.", 'Ami')
end
