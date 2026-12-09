--!strict
-- Roblox Studio Command Bar / Plugin helper:
-- Select your imported Model in Explorer, paste this in the Command Bar,
-- edit PALETTE from <Name>_Roblox.roblox.json, and run!

local Selection = game:GetService("Selection")

-- Example palette (replace with your exported .roblox.json colors)
local PALETTE: { [string]: { color: Color3, material: Enum.Material? } } = {
	-- ["PetBear_Body"] = { color = Color3.fromHex("#8B5A2B"), material = Enum.Material.SmoothPlastic },
	-- ["PetBear_Eyes"] = { color = Color3.fromHex("#111111"), material = Enum.Material.SmoothPlastic },
}

local DEFAULT_MATERIAL = Enum.Material.SmoothPlastic
local COLLISION_FIDELITY = Enum.CollisionFidelity.Box -- Use Box or Hull for low-poly performance

local selected = Selection:Get()
assert(#selected > 0, "Select your imported Roblox Model first!")

for _, root in ipairs(selected) do
	for _, desc in ipairs(root:GetDescendants()) do
		if desc:IsA("MeshPart") then
			desc.Material = DEFAULT_MATERIAL
			pcall(function()
				desc.CollisionFidelity = COLLISION_FIDELITY
			end)
			local entry = PALETTE[desc.Name]
			if entry then
				desc.Color = entry.color
				if entry.material then
					desc.Material = entry.material
				end
			end
		end
	end
end

print("[roblox_apply_palette] Applied SmoothPlastic, CollisionFidelity, and palette colors!")
