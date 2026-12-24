// kit_murals.swift <textures folder>: pictures drawn without any outside material.
// kit_mural.png: eight old painted adverts for blank gables, trade words only, four Romanian and four Italian (2 x 4).
// kit_weather.png gets its fourth channel here: eight scrawls for walls and shutters, taken from our own life_decals.png (2 x 4).
import AppKit
let F = CommandLine.arguments[1]
func canvas(_ w: Int, _ h: Int) -> NSBitmapImageRep { NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: w * 4, bitsPerPixel: 32)! }
func load(_ p: String) -> NSBitmapImageRep { NSBitmapImageRep(data: try! Data(contentsOf: URL(fileURLWithPath: p)))! }
func save(_ r: NSBitmapImageRep, _ p: String) { try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: p)) }
func rgb(_ h: Int) -> NSColor { NSColor(deviceRed: CGFloat(h >> 16) / 255, green: CGFloat(h >> 8 & 255) / 255, blue: CGFloat(h & 255) / 255, alpha: 1) }
struct Ad { let big: String, small: String, font: String, bg: Int, fg: Int, accent: Int }
let ads = [Ad(big: "CEASORNICAR", small: "ceasuri · verighete · reparații", font: "Rockwell-Bold", bg: 0x2f4a63, fg: 0xefe3c4, accent: 0xc9a14a), Ad(big: "CAFEA · CEAI", small: "zahăr și coloniale", font: "Futura-Bold", bg: 0x7a2e24, fg: 0xf2dfb4, accent: 0xe0b050),
    Ad(big: "TIPOGRAFIE", small: "cărți de vizită · afișe · registre", font: "Copperplate-Bold", bg: 0xd8c69a, fg: 0x2a2620, accent: 0x8a2f28), Ad(big: "LEMNE ȘI CĂRBUNI", small: "la domiciliu", font: "Futura-CondensedExtraBold", bg: 0x37473a, fg: 0xeee2c0, accent: 0xb5562f),
    Ad(big: "MOBILI", small: "fabbrica e magazzino nel cortile", font: "Futura-Bold", bg: 0xd9b45a, fg: 0x5a1f1a, accent: 0x2e4a5a), Ad(big: "VINI E OLII", small: "all'ingrosso e al minuto", font: "Rockwell-Bold", bg: 0x4a2430, fg: 0xf0ddb0, accent: 0x8a9a4a),
    Ad(big: "AUTORIMESSA", small: "lavaggio · ingrassaggio · officina", font: "Futura-CondensedExtraBold", bg: 0x26466a, fg: 0xf0ead8, accent: 0xd06a30), Ad(big: "CAPPELLI", small: "ombrelli · guanti · bastoni", font: "Copperplate-Bold", bg: 0xcfc3a4, fg: 0x23302c, accent: 0x9a4a30)]
let W = 1024, H = 1024, cw = 512, ch = 256
let m = canvas(W, H); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: m)
for (i, a) in ads.enumerated() {
    let r = NSRect(x: i % 2 * cw, y: H - ch - i / 2 * ch, width: cw, height: ch); rgb(a.bg).setFill(); r.fill()
    rgb(a.accent).setStroke(); let b = NSBezierPath(rect: r.insetBy(dx: 12, dy: 12)); b.lineWidth = 6; b.stroke()
    rgb(a.accent).setFill()
    if i % 3 == 0 { for k in 0..<12 { let t = Double(k) / 12 * 2 * Double.pi, c = NSPoint(x: r.midX, y: r.minY + 206); let p = NSBezierPath(); p.move(to: c); p.line(to: NSPoint(x: c.x + 30 * cos(t), y: c.y + 30 * sin(t))); p.lineWidth = 5; rgb(a.accent).setStroke(); p.stroke() } }
    else if i % 3 == 1 { NSRect(x: r.minX + 40, y: r.minY + 200, width: Double(cw) - 80, height: 10).fill() } else { for k in -2...2 { NSBezierPath(ovalIn: NSRect(x: r.midX + Double(k) * 40 - 7, y: r.minY + 200, width: 14, height: 14)).fill() } }
    func line(_ t: String, _ f: String, _ want: Double, _ size: Double, _ y: Double, _ c: Int) {
        var s = size; var at: [NSAttributedString.Key: Any] = [.font: NSFont(name: f, size: s) ?? NSFont.boldSystemFont(ofSize: s), .foregroundColor: rgb(c)]; let w = (t as NSString).size(withAttributes: at).width
        if w > want { s *= want / w; at[.font] = NSFont(name: f, size: s) ?? NSFont.boldSystemFont(ofSize: s) }; let z = (t as NSString).size(withAttributes: at); (t as NSString).draw(at: NSPoint(x: r.midX - z.width / 2, y: r.minY + y - z.height / 2), withAttributes: at) }
    line(a.big, a.font, 430, 92, 128, a.fg); line(a.small, "Georgia-Italic", 400, 32, 58, a.fg)
}
NSGraphicsContext.current?.flushGraphics(); save(m, F + "/kit/kit_mural.png")
let d = load(F + "/life_decals.png"), w0 = load(F + "/kit/kit_weather.png"), s = canvas(1024, 1024); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: s); NSGraphicsContext.current?.imageInterpolation = .high
let one = Double(d.pixelsWide) / 4, high = Double(d.pixelsHigh) / 8     // eight scrawls in the top quarter, 4 x 2
for i in 0..<8 { let cg = d.cgImage!.cropping(to: CGRect(x: Double(i % 4) * one, y: Double(i / 4) * high, width: one, height: high))!; NSGraphicsContext.current!.cgContext.draw(cg, in: CGRect(x: i % 2 * 512 + 8, y: 1024 - 256 - i / 2 * 256 + 6, width: 496, height: 244)) }
NSGraphicsContext.current?.flushGraphics()
if w0.samplesPerPixel > 3 { print("kit_weather.png already has its fourth channel"); exit(0) }
// written by hand: a picture whose colour must survive where the fourth channel is 0
let o = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1024, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bitmapFormat: .alphaNonpremultiplied, bytesPerRow: 4096, bitsPerPixel: 32)!
let q = w0.bitmapData!, n = w0.bitsPerPixel / 8, a = s.bitmapData!, t = o.bitmapData!
for y in 0..<1024 { for x in 0..<1024 { for k in 0..<3 { t[y * 4096 + x * 4 + k] = q[y * w0.bytesPerRow + x * n + k] }; t[y * 4096 + x * 4 + 3] = a[y * s.bytesPerRow + x * 4 + 3] } }
save(o, F + "/kit/kit_weather.png")
