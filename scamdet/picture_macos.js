// Reads the text in one picture with the text recognition that is part of macOS (Apple's Vision framework).
// Not the team's work: this file only calls the system's tool. It is run by scamdet/picture.py:
//
//   osascript -l JavaScript picture_macos.js PICTURE LANGUAGE [LANGUAGE ...]
//
// Prints JSON: {"lines": [{"text", "confidence", "x", "y", "h"}]}.
// x and y are the bottom-left corner of the line's box and h its height, all between 0 and 1.
ObjC.import('Foundation');
ObjC.import('CoreGraphics');
ObjC.import('Vision');

function run(argv) {
  const url = $.NSURL.fileURLWithPath(argv[0]);
  const handler = $.VNImageRequestHandler.alloc.initWithURLOptions(url, $.NSDictionary.dictionary);
  const request = $.VNRecognizeTextRequest.alloc.init;
  request.setRecognitionLevel(0); // the accurate way, not the fast one
  request.setUsesLanguageCorrection(false); // no dictionary: Uzbek is not among the tool's languages
  request.setRecognitionLanguages($(argv.slice(1)));
  const error = Ref();
  if (!handler.performRequestsError($([request]), error)) {
    return JSON.stringify({error: ObjC.unwrap(error[0].localizedDescription)});
  }
  const round = (number) => Math.round(number * 10000) / 10000;
  const results = request.results;
  const lines = [];
  for (let i = 0; i < results.count; i++) {
    const seen = results.objectAtIndex(i);
    const best = seen.topCandidates(1).objectAtIndex(0);
    const box = seen.boundingBox;
    lines.push({
      text: ObjC.unwrap(best.string),
      confidence: round(best.confidence),
      x: round(box.origin.x),
      y: round(box.origin.y),
      h: round(box.size.height),
    });
  }
  return JSON.stringify({lines: lines});
}
