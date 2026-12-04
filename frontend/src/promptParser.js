export function understandPrompt(raw) {
  const text = raw.trim();
  const lower = text.toLowerCase();
  const count = Number((lower.match(/\b(\d{1,2})\b/) || [])[1]) || 25;

  let service = "Video Editing";
  if (/automation|automate|workflow|lead follow[- ]?up|crm|appointment reminders|customer enquiry|customer inquiry|enquiry management|inquiry management|ai assistant/.test(lower)) service = "Business Automation";
  else if (/\bseo\b/.test(lower)) service = "SEO";
  else if (/video editing|reels|short[- ]form video|video content|youtube shorts|tiktok videos/.test(lower)) service = "Video Editing";
  else if (/graphic design|logo|branding|menu design|poster/.test(lower)) service = "Graphic Design";
  else if (/web development|web design|build a website|website development|website design|need (?:a )?website|create (?:a )?website|landing page/.test(lower)) service = "Web Development";
  else if (/social media management|social media marketing|manage(?:ment)?\s+(?:their\s+)?(?:instagram|facebook|social)|(?:improve|manage|help with|grow|handle)\s+(?:their\s+)?(?:social media|instagram|facebook)|social media presence|social media/.test(lower)) service = "Social Media Management";

  else if (/animation|motion graphics|3d animation|animated videos/.test(lower)) service = "Animation";
  else if (/copywriting|content writing|blog writing|website copy|product descriptions/.test(lower)) service = "Copywriting";
  else if (/ui\s*\/?\s*ux|user interface|user experience/.test(lower)) service = "UI/UX Design";
  else if (/email marketing|email campaigns|newsletter marketing/.test(lower)) service = "Email Marketing";
  else if (/paid ads|google ads|facebook ads|meta ads|ppc|paid advertising/.test(lower)) service = "Paid Advertising";
  else if (/virtual assistant|administrative support|admin assistance/.test(lower)) service = "Virtual Assistance";
  else if (/photography|product photos|photo editing/.test(lower)) service = "Photography";
  else if (/translation|translate|localization/.test(lower)) service = "Translation";
  else if (/data entry|data processing/.test(lower)) service = "Data Entry";


  const locationMatch = lower.match(/\b(?:in|around|near|from)\s+(?:the\s+)?([a-z][a-z\s,.-]{1,45}?)(?=\s+(?:that|who|which|needing|need|with|for|looking|requiring|and|having)\b|[,.;]|$)/i);
  let location = "United States";
  if (lower.includes("worldwide") || lower.includes("global") || lower.includes("international")) location = "Worldwide";
  else if (locationMatch) {
    const rawLocation = locationMatch[1].trim().replace(/\s+/g, " ");
    const key = rawLocation.replace(/[,.]/g, "").trim();
    const known = {
      "united states": "United States", "united states of america": "United States", "united states america": "United States",
      "usa": "United States", "us": "United States", "america": "United States",
      "united kingdom": "United Kingdom", "uk": "United Kingdom", "great britain": "United Kingdom",
      "india": "India", "lucknow": "Lucknow, India", "mumbai": "Mumbai, India",
      "delhi": "Delhi, India", "bangalore": "Bengaluru, India", "bengaluru": "Bengaluru, India", "me": "Lucknow, India", "my area": "Lucknow, India", "nearby": "Lucknow, India"
    };
    location = known[key] || rawLocation.replace(/\b[a-z]/g, c => c.toUpperCase());
  } else if (/\blucknow\b/.test(lower)) location = "Lucknow, India";
  else if (/\bmumbai\b/.test(lower)) location = "Mumbai, India";
  else if (/\b(delhi|new delhi)\b/.test(lower)) location = "Delhi, India";
  else if (/\b(india|indian)\b/.test(lower)) location = "India";
  else if (/\b(worldwide|global|international)\b/.test(lower)) location = "Worldwide";
  else if (/\b(nearby|my area)\b/.test(lower)) location = "Lucknow, India";

  let cleaned = text.replace(/^\s*(please\s+)?(find|search|discover|look for|get me|find me)\s+/i, "");
  cleaned = cleaned.replace(/\b\d{1,2}\b/g, " ").trim();
  const locationPhrase = cleaned.match(/\b(?:in|around|near|from)\s+(?:the\s+)?[a-z][a-z\s,.-]{1,45}?(?=\s+(?:that|who|which|needing|need|with|for|looking|requiring|and|having)\b|[,.;]|$)/i);
  if (locationPhrase) cleaned = cleaned.slice(0, locationPhrase.index);
  cleaned = cleaned.split(/\b(?:that|who|which|needing|need|looking for|requiring|with|having)\b/i)[0];
  let niche = cleaned
    .replace(/\b(?:public|listed|email|emails|mail|contact|details|website|websites|instagram|reels|short[- ]form video|video editing|video content|youtube shorts|tiktok videos|graphic design|branding|logo design|web development|website development|social media management|social media marketing|seo|clients|businesses|business|companies|company|please|better|their|a|an|the|for|to|me|nearby|my area|find|search|discover)\b/ig, " ")
    .replace(/[^\p{L}\p{N}\s&'-]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (/automation|automate|workflow|lead follow[- ]?up|crm|ai assistant/.test(lower) && /business|company|worldwide|global|any business|customer enquir|customer inquir/.test(lower)) niche = "businesses";
  return {
    niche: niche.length >= 2 ? niche : "local businesses",
    location,
    service,
    quantity: Math.max(5, Math.min(50, count))
  };
}
