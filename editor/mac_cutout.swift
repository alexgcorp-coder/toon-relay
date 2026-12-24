// mac_cutout PICTURE FOLDER : a white-on-black mask of every main thing in the picture, found by Apple's Vision on this Mac.
import CoreImage
import Foundation
import ImageIO
import Vision

let picture = URL(fileURLWithPath: CommandLine.arguments[1])
let folder = URL(fileURLWithPath: CommandLine.arguments[2])
guard let source = CGImageSourceCreateWithURL(picture as CFURL, nil), let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { exit(1) }
let request = VNGenerateForegroundInstanceMaskRequest()
let handler = VNImageRequestHandler(cgImage: image)
try handler.perform([request])
if let found = request.results?.first {
    let context = CIContext()
    for thing in found.allInstances {
        let mask = CIImage(cvPixelBuffer: try found.generateScaledMaskForImage(forInstances: IndexSet(integer: thing), from: handler))
        try context.writePNGRepresentation(of: mask, to: folder.appendingPathComponent("\(thing).png"), format: .L8, colorSpace: CGColorSpace(name: CGColorSpace.linearGray)!)
    }
}
