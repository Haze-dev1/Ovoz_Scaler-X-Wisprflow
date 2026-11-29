"use client";

import { useState } from "react";
import localFont from "next/font/local";
import { ArrowRight, Phone } from "lucide-react";

const telugu = localFont({ src: "./fonts/NotoSansTelugu.ttf", weight: "400", display: "swap", preload: false });
const kannada = localFont({ src: "./fonts/NotoSansKannada.ttf", weight: "400", display: "swap", preload: false });
const examples = {
  hi: { name: "Hindi", native: "हिन्दी", question: "नाश्ते से पहले पीली गोली ली थी?", reply: "नहीं, दवा खत्म हो गई है।", font: "" },
  te: { name: "Telugu", native: "తెలుగు", question: "అల్పాహారానికి ముందు పసుపు రంగు మాత్ర తీసుకున్నారా?", reply: "లేదు, మందులు అయిపోయాయి.", font: telugu.className },
  kn: { name: "Kannada", native: "ಕನ್ನಡ", question: "ಉಪಾಹಾರಕ್ಕೆ ಮೊದಲು ಹಳದಿ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿದ್ದೀರಾ?", reply: "ಇಲ್ಲ, ಔಷಧಿ ಮುಗಿದಿದೆ.", font: kannada.className },
} as const;
type Language = keyof typeof examples;

export function LanguagePreview() {
  const [language, setLanguage] = useState<Language>("hi");
  const example = examples[language];
  return <div className="preview-lane conversation-lane">
    <h3><Phone aria-hidden="true" /> A familiar local language <ArrowRight aria-hidden="true" /></h3>
    <div className="language-choices" role="group" aria-label="Conversation language previews">
      {(Object.keys(examples) as Language[]).map((key) => <button type="button" key={key} aria-pressed={language === key} aria-controls="conversation-preview" onClick={() => setLanguage(key)}>
        {examples[key].name}<span lang={key} className={examples[key].font}>{examples[key].native}</span>
      </button>)}
    </div>
    <div className="voice-trace" aria-hidden="true">{[9,16,12,25,31,18,36,23,14,27,39,21,15,30,19,11,25,33,17,10,22].map((height,i)=><i key={i} style={{height}} />)}</div>
    <div id="conversation-preview" className={example.font} lang={language} aria-live="polite" aria-atomic="true"><p className="preview-speech">“{example.question}”</p><p className="preview-reply">“{example.reply}”</p></div>
    <p className="meta">“No, I’ve run out of my medicine.”</p>
    <p className="language-note">Hindi prototype · Telugu and Kannada previews</p>
  </div>;
}
