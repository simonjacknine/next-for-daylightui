local _, NS = ...

function NS.Readable(v)
    return not (issecretvalue and issecretvalue(v))
end

function NS.Number(v)
    return NS.Readable(v) and type(v) == "number" and v > -math.huge and v < math.huge
end

function NS.Integer(v, minimum, maximum)
    return NS.Number(v) and v >= (minimum or 1) and v <= (maximum or 2147483647) and v % 1 == 0
end

function NS.Scale(slot)
    local scale, parent = slot:GetEffectiveScale(), UIParent:GetEffectiveScale()
    if NS.Number(scale) and scale > 0 and NS.Number(parent) and parent > 0 then return scale / parent end
end

function NS.Position(slot, width)
    local x, y = slot:GetCenter()
    local scale, height = NS.Scale(slot), slot:GetHeight()
    if not scale or not NS.Number(x) or not NS.Number(y) or not NS.Number(height) then return end
    local size = math.min(width or 16, height)
    if size > 0 then return x * scale, y * scale, size * scale end
end

function NS.InBounds(x, y, size)
    if not NS.Number(x) or not NS.Number(y) or not NS.Number(size) or size <= 0 then return false end
    local half = size / 2
    if x < half or y < half then return false end
    local w = UIParent.GetWidth and UIParent:GetWidth()
    local h = UIParent.GetHeight and UIParent:GetHeight()
    if NS.Number(w) and w > 0 and x + half > w then return false end
    if NS.Number(h) and h > 0 and y + half > h then return false end
    return true
end
