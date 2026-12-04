"""Evidence-led business operations diagnosis.

This module intentionally uses transparent public-page rules rather than pretending
to know a company's private workflows. Every operational pain point is a hypothesis
until confirmed with the owner.
"""
import re
from urllib.parse import urlparse

RULES = [
    {
        "id": "invoice_recovery", "name": "Invoice and payment follow-up",
        "terms": ("invoice", "accounts receivable", "payment terms", "pay now", "billing", "outstanding balance", "late payment"),
        "problem": "Payment administration may involve recurring invoice and due-date tracking.",
        "solution": "A receivables tracker that flags due dates, prepares polite reminders and escalates exceptions for human review.",
        "value": "Improve visibility over outstanding invoices and reduce manual reminder work; validate overdue volume and days-to-payment with the owner.",
        "question": "How are invoices, due dates and overdue-payment reminders currently tracked?",
        "demo": "Show sample invoices moving from issued to due to overdue, with reminder drafts and a human approval step.",
        "fit": 24, "impact": 5, "family": "Revenue operations",
    },
    {
        "id": "quote_followup", "name": "Quote and estimate follow-up",
        "terms": ("request a quote", "get a quote", "free estimate", "estimate request", "pricing enquiry", "custom quote"),
        "problem": "The business invites quote or estimate requests; tracking response and follow-up may be operationally important.",
        "solution": "A quote pipeline that records requests, assigns an owner, tracks quote status and reminds staff about unanswered or pending estimates.",
        "value": "Make quote requests and pending decisions visible; measure response time and quote-to-sale conversion before promising revenue gains.",
        "question": "Where do quote requests arrive, and how do you track estimates that are waiting for a customer decision?",
        "demo": "Submit a sample quote request, assign it, mark an estimate as sent and trigger a follow-up task.",
        "fit": 23, "impact": 5, "family": "Revenue operations",
    },
    {
        "id": "appointment_ops", "name": "Appointment and no-show reduction",
        "terms": ("book appointment", "appointment", "reservation", "schedule a visit", "book now", "consultation"),
        "problem": "The site promotes appointments or reservations, making booking coordination and reminders a workflow worth checking.",
        "solution": "A booking request tracker with confirmations, reminder messages, reschedule handling and a daily exception list.",
        "value": "Reduce manual booking coordination and make upcoming appointments easier to manage; validate no-show rates and current reminder practices.",
        "question": "Are bookings confirmed and reminders sent automatically today, or does staff handle these steps manually?",
        "demo": "Show a sample booking being confirmed, reminded, rescheduled and marked complete.",
        "fit": 22, "impact": 4, "family": "Customer operations",
    },
    {
        "id": "order_support", "name": "Order status and customer support triage",
        "terms": ("add to cart", "shopping cart", "checkout", "order status", "track order", "shipping", "delivery information"),
        "problem": "The business supports online orders, where delivery, product and order-status questions can create repeat support work.",
        "solution": "A support intake and triage queue that categorizes order questions, routes exceptions and tracks unresolved requests.",
        "value": "Improve visibility of unanswered customer requests and reduce manual sorting; check existing helpdesk and order-status tools first.",
        "question": "Which customer questions repeat most often, and how are order or delivery exceptions assigned?",
        "demo": "Route sample delivery, refund and product questions into a queue, with uncertain cases escalated to a person.",
        "fit": 20, "impact": 4, "family": "Customer operations",
    },
    {
        "id": "onboarding_docs", "name": "Client onboarding and document collection",
        "terms": ("upload documents", "required documents", "client onboarding", "application form", "submit documents", "verification documents"),
        "problem": "The website requests applications or documents, so missing-item tracking and status updates may be worth investigating.",
        "solution": "A checklist-based onboarding workflow that records received items, flags missing documents and prepares reminder drafts.",
        "value": "Reduce manual chasing and make incomplete cases visible; validate average onboarding time and document rework with the team.",
        "question": "How do you know which customer or client files are incomplete, and who follows up on missing items?",
        "demo": "Create a sample case, tick off received documents and generate a reminder for one missing item.",
        "fit": 21, "impact": 4, "family": "Workflow operations",
    },
    {
        "id": "faq_triage", "name": "Repeated-question triage",
        "terms": ("frequently asked questions", "faq", "common questions", "help center", "support center"),
        "problem": "The site maintains FAQ or help content, suggesting recurring customer questions are relevant to the business.",
        "solution": "An approved-answer library with a simple intake form, categorization and human handoff for uncertain questions.",
        "value": "Reduce repeated information lookup while keeping staff in control of answers; validate which questions consume the most time.",
        "question": "Which five customer questions does your team answer repeatedly, and how are unusual cases escalated?",
        "demo": "Demonstrate three approved FAQ responses and one uncertain question routed to a human.",
        "fit": 17, "impact": 3, "family": "Customer operations",
    },
    {
        "id": "inventory_ops", "name": "Inventory exception monitoring",
        "terms": ("in stock", "out of stock", "inventory", "stock level", "restock", "wholesale", "catalog"),
        "problem": "The site displays products or stock-related information; inventory exception monitoring may be useful if stock is currently tracked manually.",
        "solution": "A low-stock and unusual-stock-change report based on the business's existing inventory export, with reorder suggestions for approval.",
        "value": "Improve stock visibility and reduce missed reorder signals; validate stockout frequency and existing inventory software first.",
        "question": "Which system holds your stock levels, and how do you currently identify items that need reordering?",
        "demo": "Import a fictional stock sheet, flag items below their reorder threshold and create an approval-ready reorder list.",
        "fit": 16, "impact": 4, "family": "Operations monitoring",
    },
    {
        "id": "reporting_ops", "name": "Recurring reporting and task reminders",
        "terms": ("monthly report", "weekly report", "case study", "project updates", "client portal", "performance report"),
        "problem": "The site emphasizes ongoing projects or performance reporting, so recurring report preparation and status collection may be worth checking.",
        "solution": "A reporting workflow that collects approved source data, prepares a draft summary and flags missing inputs for review.",
        "value": "Reduce repetitive report assembly and make missing updates visible; validate reporting hours and source-system access before proposing implementation.",
        "question": "How are recurring client or management reports prepared, and how much time does collecting updates take?",
        "demo": "Generate a sample weekly report from fictional data and flag missing updates without sending it automatically.",
        "fit": 15, "impact": 3, "family": "Workflow operations",
    },
]

def _hits(text, terms):
    return [term for term in terms if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text, re.I)]

def diagnose_business(niche, text, soup, emails, contact_urls, socials):
    """Rank opportunities only from observable public signals; never infer internal facts."""
    visible = (text or "").lower()
    candidates = []
    signals = []
    has_form = bool(soup.find_all("form"))
    if has_form:
        signals.append({"signal": "An HTML form is present on the checked page.", "type": "evidence", "strength": "weak"})
    else:
        signals.append({"signal": "No HTML form was detected on the checked page; other contact channels may exist.", "type": "context", "strength": "weak"})
    if emails:
        signals.append({"signal": "A public email address is published on the checked site.", "type": "evidence", "strength": "weak"})
    if socials:
        signals.append({"signal": "The checked site links to public social profiles.", "type": "evidence", "strength": "weak"})
    for rule in RULES:
        hits = _hits(visible, rule["terms"])
        if not hits:
            continue
        # Multiple distinct terms make the public signal more specific, but do
        # not prove that the internal process is manual or broken.
        evidence_score = min(100, 25 + len(hits) * 18)
        candidates.append({
            **rule,
            "matched_terms": hits[:5],
            "evidence_score": evidence_score,
            "evidence": "Public-page wording matched: " + ", ".join(hits[:5]) + ".",
            "confidence": "Public signal detected — internal workflow unverified",
        })
    candidates.sort(key=lambda x: (x["evidence_score"] + x["fit"], x["impact"]), reverse=True)
    if candidates:
        chosen = candidates[0]
        evidence_strength = chosen["evidence_score"]
        confidence = chosen["confidence"]
        problem = chosen["problem"]
        perspective = "As the owner, I would want to know whether this process is already handled reliably, how often exceptions occur and what staff time it consumes."
        product, solution, value = chosen["name"], chosen["solution"], chosen["value"]
        question, demo = chosen["question"], chosen["demo"]
        fit = min(95, chosen["fit"] + round(evidence_strength * 0.22))
        family = chosen["family"]
        for item in candidates[:3]:
            signals.append({"signal": item["evidence"], "type": "evidence", "strength": "moderate" if len(item["matched_terms"]) > 1 else "weak"})
        alternatives = [{"name": x["name"], "why": x["evidence"], "fit": x["fit"], "family": x["family"]} for x in candidates[1:4]]
        commercial = min(100, round(fit * 0.55 + chosen["impact"] * 7 + min(15, len(chosen["matched_terms"]) * 4)))
        rejection = ""
    else:
        niche_lower = (niche or "").lower()
        appointment_business = any(term in niche_lower for term in ("clinic", "dentist", "doctor", "salon", "spa", "therap", "consult", "fitness", "gym", "tutor", "coaching", "lawyer", "real estate", "realtor", "hotel"))
        if appointment_business:
            problem = "Appointment enquiries may require manual coordination, but the checked public page does not reveal how bookings are handled."
            perspective = "As the owner, I would want to know whether appointment requests are confirmed and reminded consistently, and whether staff spend time coordinating changes."
            product = "Appointment and reminder workflow"
            solution = "A booking request tracker with confirmations, reminder drafts, reschedule handling and a daily exception list."
            value = "Potentially reduce manual booking coordination; validate current reminder practices and no-show rates before estimating value."
            question = "Ask how appointment requests are currently recorded, confirmed and reminded, and whether no-shows are a measurable issue."
            demo = "Show a sample booking moving through request, confirmation, reminder and reschedule using fictional data."
            confidence = "Hypothesis — niche context only; internal workflow unverified"
            evidence_strength, fit, commercial, family = 8, 18, 18, "Customer operations"
            alternatives, rejection = [], ""
            signals.append({"signal": "The business category commonly involves appointments; this is contextual fit, not proof of a booking problem.", "type": "caution", "strength": "weak"})
        elif emails or contact_urls:
            problem = "Customer enquiries may arrive through public contact routes, but the checked page does not show how they are assigned or followed up."
            perspective = "As the owner, I would want to know whether every enquiry has an owner, a response deadline and a visible next step."
            product = "Enquiry capture and follow-up CRM"
            solution = "A lightweight enquiry tracker with owner notifications, status tracking and human-approved follow-up drafts."
            value = "Potentially improve enquiry visibility and follow-up consistency; validate enquiry volume and current response times before estimating revenue impact."
            question = "Ask how new enquiries are recorded, who replies and how the team tracks follow-ups that are still waiting."
            demo = "Show a sample enquiry being captured, assigned, tracked and given a human-reviewed follow-up draft."
            confidence = "Hypothesis — public contact route only; internal workflow unverified"
            evidence_strength, fit, commercial, family = 6, 16, 14, "Revenue operations"
            alternatives, rejection = [], ""
            signals.append({"signal": "A public contact route exists, but this does not establish that enquiries are being missed.", "type": "caution", "strength": "weak"})
        else:
            problem = "No specific operational pain point was verified from the checked public page."
            perspective = "I would not buy an automation based on this evidence alone. I would first ask how enquiries, payments, documents and recurring admin work are currently handled."
            product = "No automation offer recommended yet"
            solution = "Conduct a short discovery conversation before designing anything. Do not sell a generic chatbot or workflow without confirming a repeated, costly task."
            value = "No ROI estimate is justified from the available public evidence."
            question = "Which recurring administrative task causes the most delays, rework or missed revenue for your team?"
            demo = "Do not build a demo yet. First confirm one repeated workflow, its volume, owner and current cost."
            confidence = "Insufficient public evidence — discovery required"
            evidence_strength, fit, commercial, family = 0, 0, 0, "Unqualified"
            alternatives, rejection = [], "Insufficient evidence of a specific operational workflow"
            signals.append({"signal": "No specific automation trigger was found in the checked public page.", "type": "caution", "strength": "none"})
    if not has_form:
        signals.append({"signal": "A missing homepage form does not prove that enquiries are lost; other contact channels may exist.", "type": "caution", "strength": "weak"})
    # A public site cannot reveal invoice ageing, lead response times, no-show
    # rates, staffing cost or internal software. Never manufacture an ROI.
    return {
        "owner_problem_hypothesis": problem,
        "owner_perspective": perspective,
        "recommended_automation": product,
        "automation_solution": solution,
        "business_value": value,
        "demo_plan": demo,
        "discovery_question": question,
        "diagnosis_confidence": confidence,
        "owner_signals": signals,
        "automation_fit_score": fit,
        "ranked_automation_alternatives": alternatives,
        "evidence_strength_score": evidence_strength,
        "commercial_priority_score": commercial,
        "automation_family": family,
        "rejection_reason": rejection,
    }
