import Vision
import CoreImage
import Foundation
let args=CommandLine.arguments
guard args.count==3 || args.count==7, let input=CIImage(contentsOf:URL(fileURLWithPath:args[1]),options:[.applyOrientationProperty:true]) else {exit(2)}
var img=input
if args.count==7 {
 let v=args[3...6].map {Double($0)! / 100}
 let w=input.extent.width,h=input.extent.height
 img=input.cropped(to:CGRect(x:v[0]*w,y:(1-v[1]-v[3])*h,width:v[2]*w,height:v[3]*h).integral)
}
let context=CIContext(options:[.useSoftwareRenderer:true])
guard let source=context.createCGImage(img,from:img.extent) else {exit(5)};let handler=VNImageRequestHandler(cgImage:source)
let request=VNGenerateForegroundInstanceMaskRequest()
do {
 try handler.perform([request])
 guard let mask=request.results?.first,!mask.allInstances.isEmpty else {exit(3)}
 let pixels=try mask.generateMaskedImage(ofInstances:mask.allInstances,from:handler,croppedToInstancesExtent:false)
 let out=URL(fileURLWithPath:args[2])
 guard !FileManager.default.fileExists(atPath:out.path) else {exit(4)}
 var result=CIImage(cvPixelBuffer:pixels)
 // Optional verified opaque interior, in normalized top-left coordinates
 if let box=ProcessInfo.processInfo.environment["SOLID_RECT"] {
    let a=box.split(separator:",").compactMap{Double($0)}
    guard a.count==4 else {exit(6)}
    let w=result.extent.width,h=result.extent.height
    let rect=CGRect(x:w*a[0],y:h*(1-a[1]-a[3]),width:w*a[2],height:h*a[3])
    result=CIImage(cgImage:source).cropped(to:rect).composited(over:result)
 }
 try context.writePNGRepresentation(of:result,to:out,format:.RGBA8,colorSpace:CGColorSpace(name:CGColorSpace.sRGB)!)
} catch {print(error);exit(1)}
