'use strict';
/* English / Hindi switch. English text is the key; the page keeps working in English if a string is missing.
   A MutationObserver translates text that the app adds later, so most code needs no changes. */
const L = (() => {
  const HI = {
    'Daily Nutrition Advisor': 'डेली न्यूट्रिशन एडवाइज़र', 'Skip to content': 'सीधे सामग्री पर जाएँ', 'Daily Nutrition Advisor home': 'डेली न्यूट्रिशन एडवाइज़र होम',
    'Page sections': 'पेज के हिस्से', 'My plan': 'मेरा प्लान', 'Tools': 'टूल्स', 'Guest mode': 'अतिथि मोड', 'Log in': 'लॉग इन', 'Log out': 'लॉग आउट',
    'Dark': 'डार्क', 'Light': 'लाइट', 'Switch to dark mode': 'डार्क मोड चालू करें', 'Switch to light mode': 'लाइट मोड चालू करें', 'Administrator': 'एडमिन',
    'What should you eat today?': 'आज आपको क्या खाना चाहिए?',
    'Tell us about yourself. You get your calories, protein, water and four meals you can picture on your plate.': 'अपने बारे में बताइए। आपको कैलोरी, प्रोटीन, पानी और चार भोजन तस्वीरों के साथ मिलेंगे।',
    'Your name': 'आपका नाम', 'Age': 'उम्र', 'Gender': 'लिंग', 'Male': 'पुरुष', 'Female': 'महिला', 'Height': 'लंबाई', 'Weight': 'वज़न', 'cm': 'सेमी', 'kg': 'किग्रा',
    'How active are you?': 'आप कितने सक्रिय हैं?', 'Sedentary: little or no exercise': 'कम सक्रिय: बहुत कम या बिल्कुल व्यायाम नहीं',
    'Lightly active: exercise 1 to 3 days a week': 'हल्के सक्रिय: हफ़्ते में 1 से 3 दिन व्यायाम', 'Moderately active: exercise 3 to 5 days a week': 'मध्यम सक्रिय: हफ़्ते में 3 से 5 दिन व्यायाम',
    'Very active: exercise 6 to 7 days a week': 'बहुत सक्रिय: हफ़्ते में 6 से 7 दिन व्यायाम', 'Your goal': 'आपका लक्ष्य', 'Goal': 'लक्ष्य', 'Lose weight': 'वज़न घटाना',
    'Stay the same': 'वज़न बनाए रखना', 'Gain weight': 'वज़न बढ़ाना', 'What do you eat?': 'आप क्या खाते हैं?', 'Food preference': 'खान-पान की पसंद', 'Vegetarian': 'शाकाहारी',
    'Non-veg': 'मांसाहारी', 'Vegan': 'वीगन', 'Build my plan': 'मेरा प्लान बनाओ', 'Building your plan...': 'आपका प्लान बन रहा है...',
    'Every dish in your plan comes with a picture, a portion and its calories.': 'आपके प्लान के हर व्यंजन के साथ तस्वीर, मात्रा और कैलोरी मिलती है।',
    'Your plan': 'आपका प्लान', 'Save as PDF': 'PDF में सेव करें', 'Start over': 'फिर से शुरू करें', 'Calories a day': 'रोज़ की कैलोरी', 'kcal': 'कैलोरी',
    'Protein, carbs and fats': 'प्रोटीन, कार्ब्स और फैट', 'Protein': 'प्रोटीन', 'Carbohydrates': 'कार्बोहाइड्रेट', 'Fats': 'फैट', 'Macro split': 'मैक्रो का बँटवारा',
    'Body mass index': 'बॉडी मास इंडेक्स (BMI)', 'Under': 'कम', 'Healthy': 'सही', 'Over': 'ज़्यादा', 'Obese': 'मोटापा', 'Water today': 'आज का पानी', 'litres': 'लीटर',
    'Tap a glass each time you drink one': 'हर गिलास पीने पर उस पर टैप करें', "Today's meals": 'आज का भोजन', 'This week': 'इस हफ़्ते', 'Grocery list': 'ख़रीदारी की सूची',
    'Nutrition values are estimates for a typical home serving. They are for learning and planning, not medical advice.': 'पोषण के आँकड़े घर की एक सामान्य सर्विंग के अनुमान हैं। ये सीखने और योजना के लिए हैं, चिकित्सा सलाह नहीं।',
    'Underweight': 'कम वज़न', 'Normal weight': 'सामान्य वज़न', 'Overweight': 'ज़्यादा वज़न',
    'Breakfast': 'नाश्ता', 'Lunch': 'दोपहर का खाना', 'Evening snack': 'शाम का नाश्ता', 'Snack': 'नाश्ता', 'Dinner': 'रात का खाना',
    'I ate this': 'मैंने खाया', 'Eaten': 'खाया', 'Try another dish': 'दूसरा व्यंजन देखें', 'Maintenance': 'वज़न बनाए रखना',
    'Mon': 'सोम', 'Tue': 'मंगल', 'Wed': 'बुध', 'Thu': 'गुरु', 'Fri': 'शुक्र', 'Sat': 'शनि', 'Sun': 'रवि',
    'aiming to lose weight': 'वज़न घटाने का लक्ष्य', 'aiming to gain weight': 'वज़न बढ़ाने का लक्ष्य', 'staying at the same weight': 'वज़न बनाए रखना',
    'For anyone under 18 these numbers are only a rough guide. Please plan weight changes with a doctor or dietitian.': '18 साल से कम उम्र के लिए ये आँकड़े सिर्फ़ मोटा अंदाज़ा हैं। वज़न में बदलाव डॉक्टर या डाइटीशियन की सलाह से करें।',
    /* tools */
    'Find a food': 'खाना खोजें', 'Try dal, paneer, egg, banana': 'दाल, पनीर, अंडा, केला खोजें', 'Search foods': 'खाना खोजें', 'No dish found. Try another word.': 'कोई व्यंजन नहीं मिला। दूसरा शब्द आज़माएँ।',
    'Weight progress': 'वज़न की प्रगति', "Today's weight (kg)": 'आज का वज़न (किग्रा)', "Today's weight in kg": 'आज का वज़न किग्रा में', 'Save': 'सेव करें', 'Weight saved.': 'वज़न सेव हो गया।',
    'Save your weight to start the chart.': 'चार्ट शुरू करने के लिए अपना वज़न सेव करें।', 'One entry so far. Add another tomorrow to see a trend.': 'अभी एक ही एंट्री है। रुझान देखने के लिए कल एक और जोड़ें।',
    'Scan a food photo': 'खाने की फ़ोटो स्कैन करें',
    'Take or choose a photo of your meal and the AI estimates its calories, protein, carbs and fats. These are estimates. The photo is sent to the AI service to read it and is not saved.': 'अपने खाने की फ़ोटो लें या चुनें, AI उसकी कैलोरी, प्रोटीन, कार्ब्स और फैट का अनुमान बताएगा। ये सिर्फ़ अनुमान हैं। फ़ोटो पढ़ने के लिए AI सेवा को भेजी जाती है और सेव नहीं होती।',
    'Take a photo': 'फ़ोटो लें', 'Choose from gallery': 'गैलरी से चुनें', 'Take a photo of your food': 'अपने खाने की फ़ोटो लें', 'Capture': 'फ़ोटो खींचें', 'Cancel': 'रद्द करें',
    'Looking at your food...': 'आपका खाना देखा जा रहा है...', 'No food found.': 'कोई खाना नहीं मिला।', 'Try a clearer photo with the food in the middle.': 'खाना बीच में रखकर साफ़ फ़ोटो लें।',
    'Estimated from a photo, so real values can differ a lot. Do not rely on this for medical needs.': 'यह फ़ोटो से लगाया गया अनुमान है, असली मान काफ़ी अलग हो सकते हैं। चिकित्सा ज़रूरतों के लिए इस पर भरोसा न करें।',
    "Added to today's calories.": 'आज की कैलोरी में जोड़ दिया गया।', 'Build your plan first so I can track your calories.': 'पहले अपना प्लान बनाइए, ताकि मैं आपकी कैलोरी गिन सकूँ।',
    'Ask the nutrition assistant': 'न्यूट्रिशन असिस्टेंट से पूछें', 'Checking the AI...': 'AI की जाँच हो रही है...', 'How much protein?': 'कितना प्रोटीन?', 'How much water?': 'कितना पानी?',
    'What for dinner?': 'रात में क्या खाएँ?', 'Tips to lose weight': 'वज़न घटाने के टिप्स', 'Calories in an egg': 'अंडे में कैलोरी', 'Ask': 'पूछें', 'Type your question': 'अपना सवाल लिखें',
    'Ask the nutrition assistant ': 'न्यूट्रिशन असिस्टेंट से पूछें', 'Speak your question': 'बोलकर पूछें', 'Listening...': 'सुन रहा हूँ...', 'Voice input is not supported in this browser. Try Chrome or Edge.': 'इस ब्राउज़र में आवाज़ से इनपुट नहीं चलता। Chrome या Edge आज़माएँ।',
    'Hi! Pick a question above or type your own.': 'नमस्ते! ऊपर से कोई सवाल चुनें या अपना लिखें।', 'Thinking...': 'सोच रहा हूँ...',
    'AI is on. Ask me anything: food, fitness, study habits or any other question. I am not a doctor, so check health worries with one.': 'AI चालू है। खाना, फ़िटनेस, पढ़ाई या कुछ भी पूछिए। मैं डॉक्टर नहीं हूँ, इसलिए सेहत की चिंता हो तो डॉक्टर से मिलें।',
    'The AI is not connected, so I only know basic nutrition. Add a free GEMINI_API_KEY (or ANTHROPIC_API_KEY) on the server to answer every question and to scan food photos.': 'AI जुड़ा नहीं है, इसलिए मैं सिर्फ़ बुनियादी पोषण जानता हूँ। हर सवाल के जवाब और फ़ोटो स्कैन के लिए सर्वर पर मुफ़्त GEMINI_API_KEY जोड़ें।',
    'Daily Nutrition Advisor and Health Analytics System. Estimates only, not medical advice. Food pictures are original illustrations; add your own photos in': 'डेली न्यूट्रिशन एडवाइज़र और हेल्थ एनालिटिक्स सिस्टम। सिर्फ़ अनुमान, चिकित्सा सलाह नहीं। खाने की तस्वीरें मूल चित्र हैं; अपनी फ़ोटो यहाँ जोड़ें:',
    /* account */
    'Name': 'नाम', 'Email': 'ईमेल', 'Password': 'पासवर्ड', 'New here? Create an account': 'नए हैं? खाता बनाएँ', 'Create your account': 'अपना खाता बनाएँ', 'Create account': 'खाता बनाएँ',
    'Already have an account? Log in': 'खाता पहले से है? लॉग इन करें', 'Logged out.': 'लॉग आउट हो गए।', 'Please enter your name.': 'कृपया अपना नाम लिखें।',
    'Account created. Your plans will now be saved.': 'खाता बन गया। अब आपके प्लान सेव होंगे।',
    /* analytics */
    'Your last 30 days': 'आपके पिछले 30 दिन', 'plans saved': 'प्लान सेव', 'avg kcal eaten': 'औसत कैलोरी खाई', 'of calorie target met': 'कैलोरी लक्ष्य पूरा', 'avg glasses a day': 'रोज़ औसत गिलास',
    'weight change': 'वज़न में बदलाव', 'Calories eaten against target': 'लक्ष्य के मुक़ाबले खाई गई कैलोरी', 'Tip for you': 'आपके लिए सुझाव', 'New tip': 'नया सुझाव',
    'Download PDF report': 'PDF रिपोर्ट डाउनलोड करें', 'Download CSV': 'CSV डाउनलोड करें', 'Build a plan to start tracking.': 'ट्रैकिंग शुरू करने के लिए प्लान बनाइए।', 'Save a plan to get your first tip.': 'पहला सुझाव पाने के लिए प्लान सेव करें।',
    /* grocery */
    'Grocery list for': 'ख़रीदारी की सूची:', 'Build your plan first to make a grocery list.': 'ख़रीदारी की सूची बनाने के लिए पहले अपना प्लान बनाइए।', 'Language': 'भाषा', 'Mic': 'माइक', 'Days': 'दिन', 'Could not hear': 'सुनाई नहीं दिया', 'I could not hear you. Check the microphone permission and try again.': 'मैं सुन नहीं पाया। माइक की अनुमति देखकर फिर कोशिश करें।', 'Today': 'आज', '3 days': '3 दिन', '7 days': '7 दिन', 'Print': 'प्रिंट करें', 'Copy': 'कॉपी करें', 'Share on WhatsApp': 'WhatsApp पर भेजें', 'Close': 'बंद करें',
    'Copied to the clipboard.': 'क्लिपबोर्ड पर कॉपी हो गया।', 'Could not copy. Select the text and copy it yourself.': 'कॉपी नहीं हो सका। टेक्स्ट चुनकर ख़ुद कॉपी करें।',
    'Quantities are for the dishes in your plan and are approximate. Check what you already have at home.': 'मात्राएँ आपके प्लान के व्यंजनों के लिए हैं और अनुमानित हैं। घर में जो पहले से है, उसे देख लें।',
    'Making your list...': 'सूची बन रही है...', 'Could not make the list.': 'सूची नहीं बन सकी।', 'pcs': 'नग', 'ml': 'मिली', 'L': 'लीटर', 'g': 'ग्राम',
    /* streaks */
    'Streaks and badges': 'स्ट्रीक और बैज', 'day streak': 'दिन की स्ट्रीक', 'Best streak': 'सबसे लंबी स्ट्रीक', 'Days logged': 'दर्ज किए दिन', 'Badges earned': 'मिले बैज', 'Last 7 days': 'पिछले 7 दिन',
    'Locked': 'बंद', 'Earned': 'मिला', 'Log in to keep streaks and earn badges.': 'स्ट्रीक रखने और बैज जीतने के लिए लॉग इन करें।',
    'Log your food or water every day to build a streak. Green means food and water were on target, yellow means you logged something.': 'स्ट्रीक बनाने के लिए रोज़ खाना या पानी दर्ज करें। हरा मतलब खाना और पानी लक्ष्य पर, पीला मतलब कुछ दर्ज किया।',
    'First plan': 'पहला प्लान', 'Save your first meal plan.': 'अपना पहला भोजन प्लान सेव करें।', '3-day streak': '3 दिन की स्ट्रीक', 'Log your food or water 3 days in a row.': 'लगातार 3 दिन खाना या पानी दर्ज करें।',
    'Week warrior': 'हफ़्ते का योद्धा', 'Log 7 days in a row.': 'लगातार 7 दिन दर्ज करें।', 'Habit builder': 'आदत बनाने वाला', 'Log 14 days in a row.': 'लगातार 14 दिन दर्ज करें।',
    'Hydration hero': 'पानी का हीरो', 'Reach your water goal 3 days in a row.': 'लगातार 3 दिन पानी का लक्ष्य पूरा करें।', 'Perfect day': 'परफ़ेक्ट दिन', 'Eat all four meals and reach your water goal in one day.': 'एक दिन में चारों भोजन खाएँ और पानी का लक्ष्य पूरा करें।',
    'On target': 'लक्ष्य पर', 'Stay within your calorie target on 5 of the last 7 days.': 'पिछले 7 में से 5 दिन कैलोरी लक्ष्य के भीतर रहें।', 'Weigh-in regular': 'नियमित वज़न',
    'Save your weight 3 times.': 'अपना वज़न 3 बार सेव करें।', '30 days logged': '30 दिन दर्ज', 'Log 30 different days.': '30 अलग-अलग दिन दर्ज करें।',
  };
  const RULES = [
    [/^(.+)'s plan$/, (m) => `${m[1]} का प्लान`],
    [/^(.+), (aiming to lose weight|aiming to gain weight|staying at the same weight)$/, (m) => `${t(m[1])}, ${t(m[2])}`],
    [/^(\d+) kcal deficit$/, (m) => `${m[1]} कैलोरी की कमी`], [/^(\d+) kcal surplus$/, (m) => `${m[1]} कैलोरी ज़्यादा`],
    [/^Safe minimum \((\d+) kcal\)$/, (m) => `सुरक्षित न्यूनतम (${m[1]} कैलोरी)`],
    [/^Your goal would put you below (\d+) kcal a day, so the plan stops at that safe minimum\. Speak to a doctor or dietitian before eating less\.$/, (m) => `आपके लक्ष्य से रोज़ ${m[1]} कैलोरी से कम बनती, इसलिए प्लान उस सुरक्षित न्यूनतम पर रुका है। कम खाने से पहले डॉक्टर या डाइटीशियन से बात करें।`],
    [/^Resting burn \(BMR\): ([\d,]+) kcal\. With your activity \(TDEE\): ([\d,]+) kcal\.$/, (m) => `आराम की स्थिति में जलने वाली कैलोरी (BMR): ${m[1]} कैलोरी। गतिविधि के साथ (TDEE): ${m[2]} कैलोरी।`],
    [/^(\d+) of (\d+) glasses \(250 ml each\)$/, (m) => `${m[2]} में से ${m[1]} गिलास (हर गिलास 250 मिली)`],
    [/^([\d¼½¾]*) servings?$/, (m) => `${m[1] || '1'} सर्विंग`],
    [/^(\d+) g protein$/, (m) => `${m[1]} ग्राम प्रोटीन`], [/^(\d+) g carbs$/, (m) => `${m[1]} ग्राम कार्ब्स`], [/^(\d+) g fat$/, (m) => `${m[1]} ग्राम फैट`],
    [/^([\d.]+) g protein, ([\d.]+) g carbs, ([\d.]+) g fat$/, (m) => `${m[1]} ग्राम प्रोटीन, ${m[2]} ग्राम कार्ब्स, ${m[3]} ग्राम फैट`],
    [/^(\d+) kcal eaten$/, (m) => `${m[1]} कैलोरी खाई`], [/^(\d+) kcal left$/, (m) => `${m[1]} कैलोरी बाकी`], [/^(\d+) kcal over$/, (m) => `${m[1]} कैलोरी ज़्यादा`],
    [/^These four dishes add up to about (\d+) kcal, (\d+) g protein, (\d+) g carbs and (\d+) g fats\.$/, (m) => `ये चारों व्यंजन मिलाकर लगभग ${m[1]} कैलोरी, ${m[2]} ग्राम प्रोटीन, ${m[3]} ग्राम कार्ब्स और ${m[4]} ग्राम फैट देते हैं।`],
    [/^([\d.]+) kg (down|up) since (.+)\.$/, (m) => `${m[3]} से ${m[1]} किग्रा ${m[2] === 'down' ? 'कम' : 'ज़्यादा'}।`],
    [/^([\d,]+) kcal in total$/, (m) => `कुल ${m[1]} कैलोरी`], [/^Add (\d+) kcal to today$/, (m) => `आज में ${m[1]} कैलोरी जोड़ें`],
    [/^Confidence: (low|medium|high)\.\s*(.*)$/, (m) => `भरोसा: ${{ low: 'कम', medium: 'मध्यम', high: 'अधिक' }[m[1]]}। ${m[2]}`],
    [/^(\d+) day streak$/, (m) => `${m[1]} दिन की स्ट्रीक`], [/^Welcome back, (.+)\.$/, (m) => `वापसी पर स्वागत है, ${m[1]}।`],
    [/^Grocery list for (.+)$/, (m) => `ख़रीदारी की सूची: ${t(m[1])}`],
    [/^([\d,]+) kcal$/, (m) => `${m[1]} कैलोरी`],
    [/^(\d+) of (\d+)$/, (m) => `${m[1]} / ${m[2]}`],
  ];
  const TEMPLATES = {   // sentences with values inside, used through L.f()
    healthy_inside: ['A healthy weight for your height is {min} to {max} kg. You are already inside this range.', 'आपकी लंबाई के हिसाब से सही वज़न {min} से {max} किग्रा है। आप पहले से इसी सीमा में हैं।'],
    healthy_above: ['A healthy weight for your height is {min} to {max} kg. You are {diff} kg above it.', 'आपकी लंबाई के हिसाब से सही वज़न {min} से {max} किग्रा है। आप इससे {diff} किग्रा ऊपर हैं।'],
    healthy_below: ['A healthy weight for your height is {min} to {max} kg. You are {diff} kg below it.', 'आपकी लंबाई के हिसाब से सही वज़न {min} से {max} किग्रा है। आप इससे {diff} किग्रा नीचे हैं।'],
    weeks_loss: [' At a safe pace of 0.5 kg a week you could reach it in about {weeks} weeks.', ' हफ़्ते में 0.5 किग्रा की सुरक्षित रफ़्तार से आप लगभग {weeks} हफ़्तों में वहाँ पहुँच सकते हैं।'],
    weeks_gain: [' At a steady pace of 0.35 kg a week you could reach it in about {weeks} weeks.', ' हफ़्ते में 0.35 किग्रा की स्थिर रफ़्तार से आप लगभग {weeks} हफ़्तों में वहाँ पहुँच सकते हैं।'],
    glass_n: ['Glass {n}', 'गिलास {n}'],
  };
  let lang = 'en';
  const orig = new WeakMap(), origAttr = new WeakMap(), lastSet = new WeakMap();   // lastSet: attribute values this script wrote itself
  const ATTRS = ['placeholder', 'aria-label', 'title'];
  let busy = false;

  function t(s) {
    if (lang !== 'hi' || !s) return s;
    const core = s.trim(); if (!core) return s;
    if (HI[core] !== undefined) return s.replace(core, HI[core]);
    for (const [re, fn] of RULES) { const m = core.match(re); if (m) return s.replace(core, fn(m)); }
    return s;
  }
  function f(key, vars) {
    const [en, hi] = TEMPLATES[key]; let out = lang === 'hi' ? hi : en;
    for (const k in vars) out = out.replaceAll(`{${k}}`, vars[k]);
    return out;
  }
  function textNode(n) {
    if (!orig.has(n)) orig.set(n, n.nodeValue);
    const o = orig.get(n), tr = t(o);
    if (n.nodeValue !== tr) n.nodeValue = tr;
  }
  function attrs(el) {
    for (const a of ATTRS) {
      if (!el.hasAttribute || !el.hasAttribute(a)) continue;
      const m = origAttr.get(el) || {}; if (m[a] === undefined) m[a] = el.getAttribute(a); origAttr.set(el, m);
      const tr = t(m[a]);
      if (el.getAttribute(a) !== tr) { el.setAttribute(a, tr); const s = lastSet.get(el) || {}; s[a] = tr; lastSet.set(el, s); }
    }
  }
  function skip(el) { return !el || !el.closest || el.closest('script,style,[data-no-i18n]'); }
  function walk(root) {
    if (root.nodeType === 3) { if (!skip(root.parentElement)) textNode(root); return; }
    if (root.nodeType !== 1 || skip(root)) return;
    attrs(root);
    const it = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) {
      if (n.nodeType === 3) { if (!skip(n.parentElement) && n.nodeValue.trim()) textNode(n); } else if (!skip(n)) attrs(n);
    }
  }
  function restore(root) {
    const it = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let n = it.currentNode; n; n = it.nextNode()) {
      if (n.nodeType === 3 && orig.has(n)) n.nodeValue = orig.get(n);
      else if (n.nodeType === 1 && origAttr.has(n)) { const m = origAttr.get(n); for (const a in m) n.setAttribute(a, m[a]); }
    }
  }
  const observer = new MutationObserver((muts) => {
    if (busy || lang !== 'hi') return;
    busy = true;
    try {
      for (const m of muts) {
        m.addedNodes.forEach((n) => walk(n));
        if (m.type === 'attributes') {
          const cur = m.target.getAttribute(m.attributeName);
          if (cur === ((lastSet.get(m.target) || {})[m.attributeName])) continue;   // our own change, not the app's
          // the app changed the attribute itself: that value is the new English original
          const o = origAttr.get(m.target) || {}; o[m.attributeName] = cur; origAttr.set(m.target, o); attrs(m.target);
        }
      }
    } finally { busy = false; }
  });
  function set(next) {
    lang = next === 'hi' ? 'hi' : 'en';
    document.documentElement.lang = lang;
    busy = true;
    try { if (lang === 'hi') walk(document.body); else restore(document.body); } finally { busy = false; }
    document.title = lang === 'hi' ? HI['Daily Nutrition Advisor'] : 'Daily Nutrition Advisor';
    try { localStorage.setItem('lang', lang); } catch (e) { /* private mode */ }
  }
  observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ATTRS });
  return { t, f, set, get lang() { return lang; } };
})();
