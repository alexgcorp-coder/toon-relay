// mac_between A B COUNT PREFIX : COUNT pictures between painting A and painting B, drawn by Apple's frame interpolation on this Mac (macOS 15.4 or newer).
import CoreImage
import Foundation
import ImageIO
import UniformTypeIdentifiers
import VideoToolbox

let words = CommandLine.arguments
let count = Int(words[3])!
let plain = CIContext(options: [.workingColorSpace: NSNull(), .outputColorSpace: NSNull()])  // colours pass through unchanged
let a = CIImage(contentsOf: URL(fileURLWithPath: words[1]), options: [.colorSpace: NSNull()])!
let b = CIImage(contentsOf: URL(fileURLWithPath: words[2]), options: [.colorSpace: NSNull()])!
let width = Int(a.extent.width), height = Int(a.extent.height)
guard VTFrameRateConversionConfiguration.isSupported,
      let setup = VTFrameRateConversionConfiguration(frameWidth: width, frameHeight: height, usePrecomputedFlow: false, qualityPrioritization: .quality, revision: .revision1)
else { print("not supported on this Mac"); exit(2) }

func buffer(_ wanted: [String: Any]) -> CVPixelBuffer {
    var made: CVPixelBuffer?, details = wanted
    details[kCVPixelBufferWidthKey as String] = width
    details[kCVPixelBufferHeightKey as String] = height
    let format = wanted[kCVPixelBufferPixelFormatTypeKey as String]
    let kind = (format as? [Any])?.first as? OSType ?? format as? OSType ?? kCVPixelFormatType_64RGBAHalf
    CVPixelBufferCreate(nil, width, height, kind, details as CFDictionary, &made)
    return made!
}
func frame(_ pixels: CVPixelBuffer, _ time: Double) -> VTFrameProcessorFrame {
    VTFrameProcessorFrame(buffer: pixels, presentationTimeStamp: CMTime(seconds: time, preferredTimescale: 1000))!
}
func filled(_ image: CIImage) -> CVPixelBuffer {
    let pixels = buffer(setup.sourcePixelBufferAttributes as [String: Any])
    plain.render(image, to: pixels)
    return pixels
}

let steps = (1...count).map { Float($0) / Float(count + 1) }
let results = steps.map { _ in buffer(setup.destinationPixelBufferAttributes as [String: Any]) }
let work = VTFrameRateConversionParameters(sourceFrame: frame(filled(a), 0), nextFrame: frame(filled(b), 1), opticalFlow: nil, interpolationPhase: steps,
                                           submissionMode: .random, destinationFrames: zip(results, steps).map { frame($0, Double($1)) })!
let machine = VTFrameProcessor()
try machine.startSession(configuration: setup)
let done = DispatchSemaphore(value: 0)
var problem: Error?
machine.process(parameters: work) { _, error in problem = error; done.signal() }
done.wait()
machine.endSession()
if let problem { print(problem); exit(3) }
for (i, pixels) in results.enumerated() {
    let image = plain.createCGImage(CIImage(cvPixelBuffer: pixels, options: [.colorSpace: NSNull()]), from: CGRect(x: 0, y: 0, width: width, height: height), format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)!
    let file = CGImageDestinationCreateWithURL(URL(fileURLWithPath: "\(words[4])\(i + 1).png") as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(file, image, nil)
    CGImageDestinationFinalize(file)
}
