import hashlib
import json

from backend.app.rag.config import (
    SOP_DIR,
    DOCUMENT_DOMAINS,
    DOCUMENT_SCHEMA_VERSION,
    ensure_rag_directories,
)


DOCUMENTS = [

    # --------------------------------------------------
    # INBOUND OPERATIONS
    # --------------------------------------------------

    {
        "id": "SOP-INB-001",
        "title": "Inbound Material Receiving",
        "owner": "Inbound Operations Supervisor",
        "purpose": (
            "Control the receipt of engineering materials, "
            "including cable trays, brackets, steel components "
            "and associated handling units."
        ),
        "responsibilities": [
            "The inbound coordinator verifies the expected shipment.",
            "Receiving personnel record physical quantities and condition.",
            "The inbound supervisor reviews unresolved receiving exceptions.",
        ],
        "procedure": [
            "Identify the inbound shipment using its shipment reference and expected purchase order.",
            "Verify the supplier, delivery documentation, item identifiers and expected quantities.",
            "Count received materials by SKU and handling unit. Record batch identification where applicable.",
            "Record actual received quantities separately from expected quantities.",
            "Create a goods receipt record containing the relevant purchase order and shipment references.",
            "Route materials requiring inspection to the designated inspection process before unrestricted availability.",
            "Confirm that physical material and recorded inventory movements are reconciled.",
        ],
        "exceptions": [
            "Record unexpected material as an exception rather than assigning it to an unrelated purchase order.",
            "Escalate missing documentation, damaged packaging or unidentified items to the inbound supervisor.",
            "Do not treat unverified receipts as unrestricted available inventory.",
        ],
        "records": [
            "Inbound shipment reference",
            "Purchase order and purchase order line",
            "Goods receipt and goods receipt line",
            "SKU, batch and handling unit",
            "Received quantity and receipt timestamp",
            "Receiving exception reference",
        ],
    },

    {
        "id": "SOP-INB-002",
        "title": "ASN and Goods Receipt Verification",
        "owner": "Inbound Coordinator",
        "purpose": (
            "Reconcile advance shipment notifications, "
            "purchase order quantities and actual material receipts."
        ),
        "responsibilities": [
            "The inbound coordinator performs document reconciliation.",
            "Receiving personnel confirm the physical quantity.",
            "The supervisor authorises the resolution of receiving discrepancies.",
        ],
        "procedure": [
            "Retrieve the advance shipment notification (ASN) or expected shipment record.",
            "Match each expected item against the associated purchase order line.",
            "Compare ordered, previously received, expected and physically received quantities.",
            "Calculate shortages and excess quantities without altering the original ordered quantity.",
            "Record partial receipts against the appropriate purchase order lines.",
            "Maintain the remaining outstanding quantity until fulfilled or formally cancelled.",
            "Verify the resulting purchase order status as open, partially received or received.",
        ],
        "exceptions": [
            "Investigate duplicate delivery documentation before posting another goods receipt.",
            "Escalate over-delivery or item substitution for an authorised decision.",
            "Do not artificially increase received quantities to close a purchase order.",
        ],
        "records": [
            "ASN or inbound shipment reference",
            "Purchase order reference",
            "Expected and actual receipt quantities",
            "Outstanding purchase order quantity",
            "Goods receipt reference",
            "Discrepancy resolution record",
        ],
    },

    # --------------------------------------------------
    # QUALITY MANAGEMENT
    # --------------------------------------------------

    {
        "id": "SOP-QUA-001",
        "title": "Material Inspection and Quality Hold",
        "owner": "Quality Coordinator",
        "purpose": (
            "Prevent unverified or non-conforming material "
            "from entering unrestricted operational stock."
        ),
        "responsibilities": [
            "Receiving personnel identify inspection requirements.",
            "Quality personnel review material condition and documentation.",
            "Authorised quality personnel determine material disposition.",
        ],
        "procedure": [
            "Identify materials requiring inspection using the receipt and item records.",
            "Maintain the relationship between the material, batch and handling unit.",
            "Record the inspection outcome and any identified non-conformance.",
            "Assign quality-held stock to the QUALITY_HOLD inventory status when release requirements are not satisfied.",
            "Exclude quality-held quantities from unrestricted allocation calculations.",
            "Release material only after an authorised disposition has been recorded.",
            "Record the resulting stock-status movement and preserve the original inspection evidence.",
        ],
        "exceptions": [
            "Escalate missing certification or uncertain inspection results to the quality coordinator.",
            "Operational urgency must not override an unresolved quality hold.",
            "Do not change stock status merely to satisfy an outstanding call-off.",
        ],
        "records": [
            "Goods receipt line reference",
            "SKU and batch identification",
            "Inspection result",
            "Quality hold reason",
            "Disposition decision and authorisation",
            "Stock-status movement reference",
        ],
    },

    {
        "id": "SOP-QUA-002",
        "title": "Non-Conformance Management",
        "owner": "Quality Supervisor",
        "purpose": (
            "Document and control material non-conformances "
            "until an authorised resolution is available."
        ),
        "responsibilities": [
            "Warehouse personnel report suspected non-conformances.",
            "Quality personnel assess the affected material.",
            "The quality supervisor coordinates authorised disposition.",
        ],
        "procedure": [
            "Identify affected material using SKU, batch, handling unit and location.",
            "Record the observed condition and supporting documentation.",
            "Determine the affected quantity without changing unrelated inventory balances.",
            "Maintain the material under the appropriate restricted stock status.",
            "Identify outstanding reservations or customer orders potentially affected by the restriction.",
            "Record the authorised disposition and associated corrective actions.",
            "Verify that the final stock movement agrees with the approved disposition.",
        ],
        "exceptions": [
            "Escalate unidentified material or conflicting inspection evidence.",
            "Do not return non-conforming material to available stock without authorisation.",
            "Notify operational planning when a quality restriction threatens a delivery deadline.",
        ],
        "records": [
            "Non-conformance reference",
            "Affected item and quantity",
            "Batch and handling unit",
            "Supporting evidence",
            "Disposition authorisation",
            "Corrective stock movement",
        ],
    },

    # --------------------------------------------------
    # STORAGE AND HANDLING
    # --------------------------------------------------

    {
        "id": "SOP-STO-001",
        "title": "Material Putaway and Storage",
        "owner": "Warehouse Supervisor",
        "purpose": (
            "Maintain accurate storage locations and "
            "traceable inventory movements after receipt."
        ),
        "responsibilities": [
            "The stock coordinator identifies suitable storage locations.",
            "Warehouse personnel confirm completed putaway movements.",
            "The supervisor resolves storage capacity exceptions.",
        ],
        "procedure": [
            "Identify the material, handling unit and current inventory position.",
            "Select a compatible active storage location using item and location attributes.",
            "Check location availability, restrictions and recorded storage capacity.",
            "Confirm that the destination is permitted for the material and its stock status.",
            "Record the movement from the source position to the destination position.",
            "Preserve SKU, batch, handling unit and quantity throughout the movement.",
            "Reconcile the source and destination inventory balances.",
        ],
        "exceptions": [
            "Escalate unavailable or incompatible storage locations.",
            "Do not assign material to blocked or inactive locations.",
            "Refer physical handling and equipment requirements to approved site instructions and competent personnel.",
        ],
        "records": [
            "SKU and handling unit",
            "Source and destination locations",
            "Stock movement reference",
            "Moved quantity",
            "Movement timestamp",
            "Responsible worker",
        ],
    },

    {
        "id": "SOP-STO-002",
        "title": "Cable Tray and Steel Component Handling",
        "owner": "Materials Handling Supervisor",
        "purpose": (
            "Maintain material identification, condition "
            "and traceability for engineering components."
        ),
        "responsibilities": [
            "Warehouse personnel verify material identification.",
            "The materials supervisor reviews storage suitability.",
            "Competent authorised personnel determine physical handling methods.",
        ],
        "procedure": [
            "Identify cable trays, support brackets, structural steel components and associated accessories by SKU.",
            "Verify batch, packaging and handling-unit identifiers against warehouse records.",
            "Review documented material dimensions, weight and storage requirements.",
            "Confirm compatibility with the designated cable, general or heavy-material storage zone.",
            "Preserve identification labels during authorised handling and relocation.",
            "Record any change in material location, quantity or condition.",
            "Refer damaged, unidentified or suspect material for inspection.",
        ],
        "exceptions": [
            "Do not infer lifting capacity or equipment suitability from item descriptions alone.",
            "Refer handling methods, lifting arrangements and safety requirements to approved local procedures.",
            "Escalate damaged packaging, missing identification or uncertain material condition.",
        ],
        "records": [
            "Material SKU and description",
            "Handling-unit reference",
            "Batch identification",
            "Storage location",
            "Condition observation",
            "Stock movement reference",
        ],
    },

    # --------------------------------------------------
    # INVENTORY CONTROL
    # --------------------------------------------------

    {
        "id": "SOP-INV-001",
        "title": "Cycle Counting",
        "owner": "Inventory Control Supervisor",
        "purpose": (
            "Verify physical inventory against recorded "
            "stock balances through controlled cycle counting."
        ),
        "responsibilities": [
            "The stock coordinator prepares the count scope.",
            "The assigned counter records the observed quantity.",
            "An authorised reviewer investigates count differences.",
        ],
        "procedure": [
            "Create a cycle count identifying the warehouse, locations and inventory positions.",
            "Record the expected inventory balance at the relevant count reference time.",
            "Coordinate stock movement controls during the counting activity.",
            "Record the actual physical quantity for each cycle count line.",
            "Calculate the variance as counted quantity minus expected quantity.",
            "Create a discrepancy record for unexplained non-zero variances.",
            "Complete any required recount and review before closing the cycle count.",
        ],
        "exceptions": [
            "Investigate movements occurring during the count window.",
            "Escalate uncertain counts or unidentified handling units for further verification.",
            "Do not overwrite physical count results to match the expected quantity.",
        ],
        "records": [
            "Cycle count reference",
            "Cycle count line",
            "Inventory position and location",
            "Expected quantity",
            "Counted quantity and variance",
            "Count timestamp and assigned counter",
            "Associated discrepancy reference",
        ],
    },

    {
        "id": "SOP-INV-002",
        "title": "Stock Discrepancy Investigation",
        "owner": "Inventory Control Supervisor",
        "purpose": (
            "Investigate differences between physical stock "
            "and system inventory while preserving an audit trail."
        ),
        "responsibilities": [
            "The inventory controller investigates count variances.",
            "Warehouse personnel assist with physical verification.",
            "The authorised supervisor approves any required correction.",
        ],
        "procedure": [
            "Retrieve the stock discrepancy and associated cycle count line.",
            "Verify the expected quantity, counted quantity and recorded variance.",
            "Check SKU, location, batch, handling unit and stock status.",
            "Review inbound receipts, putaway, transfers, picking, dispatch and inventory adjustment movements.",
            "Investigate transactions around the original count timestamp.",
            "Arrange a recount where the physical quantity remains uncertain.",
            "Record the supported root cause or retain an unknown root cause when evidence is insufficient.",
            "Submit any required inventory adjustment through the authorised approval process.",
            "Verify the adjustment movement and retain the investigation evidence before resolution.",
        ],
        "exceptions": [
            "Escalate critical discrepancies and unresolved material shortages to inventory control supervision.",
            "Restrict affected stock from unrestricted allocation where an unresolved discrepancy makes the balance unreliable.",
            "Do not invent a root cause or close a discrepancy without adequate evidence.",
        ],
        "records": [
            "Stock discrepancy reference",
            "Associated cycle count line",
            "Original and recounted quantities",
            "Related stock movement references",
            "Root cause classification",
            "Investigation notes",
            "Approval and adjustment reference",
        ],
    },

    {
        "id": "SOP-INV-003",
        "title": "Inventory Adjustment and Approval",
        "owner": "Inventory Control Manager",
        "purpose": (
            "Ensure inventory balance corrections are supported "
            "by verified evidence and authorised approval."
        ),
        "responsibilities": [
            "The inventory controller proposes the adjustment.",
            "An authorised reviewer assesses the supporting evidence.",
            "The approving supervisor verifies the resulting transaction.",
        ],
        "procedure": [
            "Identify the affected inventory position and originating discrepancy.",
            "Confirm the physical quantity using the relevant count and recount evidence.",
            "Calculate the required correction and identify its direction.",
            "Record the adjustment reason and supporting investigation references.",
            "Obtain the applicable approval before posting the correction.",
            "Create a traceable inventory adjustment stock movement.",
            "Verify that the resulting inventory balance agrees with the approved quantity.",
            "Update the discrepancy resolution record without deleting the original count evidence.",
        ],
        "exceptions": [
            "Reject unsupported adjustments or requests without an identifiable inventory position.",
            "Investigate any correction that would produce an invalid negative stock balance.",
            "Do not permit an AI-generated recommendation to substitute for adjustment approval.",
        ],
        "records": [
            "Discrepancy and count references",
            "Adjustment reason",
            "Original and corrected balances",
            "Approved adjustment quantity",
            "Approving worker",
            "Adjustment movement reference",
        ],
    },

    # --------------------------------------------------
    # OUTBOUND OPERATIONS
    # --------------------------------------------------

    {
        "id": "SOP-OUT-001",
        "title": "Customer Call-Off Processing",
        "owner": "Outbound Coordinator",
        "purpose": (
            "Control customer material requests from "
            "order creation through fulfilment and confirmation."
        ),
        "responsibilities": [
            "The outbound coordinator validates the call-off.",
            "The stock team reviews material availability.",
            "The dispatch coordinator monitors fulfilment progress.",
        ],
        "procedure": [
            "Create or retrieve the customer call-off reference.",
            "Validate the customer, project reference, work package and delivery destination.",
            "Confirm the required delivery deadline and operational priority.",
            "Review each order line and calculate its net required quantity after authorised cancellations.",
            "Assess stock coverage and initiate material reservations.",
            "Monitor allocation, picking, dispatch and accepted delivery progress.",
            "Maintain the order status according to confirmed operational events.",
            "Close the order only when the applicable fulfilment and confirmation requirements are satisfied.",
        ],
        "exceptions": [
            "Escalate missing delivery information or inconsistent requested quantities.",
            "Review incomplete allocations before the required delivery deadline.",
            "Do not interpret a dispatched order as a confirmed accepted delivery.",
        ],
        "records": [
            "Call-off number",
            "Customer and project reference",
            "Work package and delivery destination",
            "Order lines and net required quantities",
            "Delivery deadline and priority",
            "Fulfilment status",
        ],
    },

    {
        "id": "SOP-OUT-002",
        "title": "Material Reservation and Allocation",
        "owner": "Stock Allocation Coordinator",
        "purpose": (
            "Allocate eligible inventory to customer order lines "
            "without double-counting or over-reserving stock."
        ),
        "responsibilities": [
            "The stock coordinator reviews eligible inventory.",
            "The allocation coordinator records reservations.",
            "The outbound supervisor reviews incomplete allocations.",
        ],
        "procedure": [
            "Retrieve the call-off line and its outstanding required quantity.",
            "Identify available inventory matching the required SKU and warehouse.",
            "Exclude restricted, blocked and otherwise ineligible inventory positions.",
            "Calculate free stock after accounting for active reservation commitments.",
            "Create reservations against eligible inventory positions without exceeding available quantities.",
            "Record partial allocation when sufficient material is unavailable.",
            "Maintain reservation consumption and release records as picking progresses.",
            "Reassess incomplete allocations when eligible stock becomes available.",
        ],
        "exceptions": [
            "Do not allocate quality-held stock without authorised release.",
            "Do not count inventory reserved for another customer order as freely available.",
            "Escalate persistent allocation shortages that threaten the delivery deadline.",
        ],
        "records": [
            "Call-off and call-off line",
            "Reservation reference",
            "Inventory position",
            "Reserved quantity",
            "Consumed and released quantities",
            "Reservation status and timestamps",
        ],
    },

    {
        "id": "SOP-OUT-003",
        "title": "Picking and Dispatch",
        "owner": "Outbound Operations Supervisor",
        "purpose": (
            "Maintain traceability between material reservations, "
            "picking tasks and outbound shipments."
        ),
        "responsibilities": [
            "The picking coordinator assigns warehouse tasks.",
            "Assigned warehouse personnel record actual picked quantities.",
            "The dispatch coordinator confirms shipment documentation.",
        ],
        "procedure": [
            "Identify the authorised reservation and associated picking task.",
            "Verify the required SKU, quantity and source inventory position.",
            "Record the actual picking outcome and any identified exception.",
            "Update reservation consumption according to the confirmed picked quantity.",
            "Record the associated movement to the designated staging position.",
            "Match staged material against the outbound shipment lines.",
            "Confirm the actual dispatched quantities and dispatch movement references.",
            "Maintain the distinction between picked, dispatched and accepted quantities.",
        ],
        "exceptions": [
            "Record blocked or interrupted picking tasks rather than marking them completed.",
            "Escalate missing stock, inconsistent quantities or unresolved quality restrictions.",
            "Do not dispatch unverified material merely to meet a planned deadline.",
        ],
        "records": [
            "Reservation reference",
            "Picking task reference",
            "Assigned worker and task status",
            "Picked and dispatched quantities",
            "Outbound shipment and shipment line",
            "Dispatch movement reference",
        ],
    },

    {
        "id": "SOP-OUT-004",
        "title": "Delivery Confirmation",
        "owner": "Delivery Coordination Supervisor",
        "purpose": (
            "Record delivery outcomes accurately and distinguish "
            "physical dispatch from customer acceptance."
        ),
        "responsibilities": [
            "The delivery coordinator obtains confirmation evidence.",
            "The responsible recorder enters accepted and rejected quantities.",
            "The supervisor investigates incomplete or disputed deliveries.",
        ],
        "procedure": [
            "Identify the outbound shipment and relevant shipment line.",
            "Verify the actual delivery timestamp and recipient reference.",
            "Record delivered, accepted and rejected quantities separately.",
            "Associate proof of delivery or equivalent confirmation evidence.",
            "Compare cumulative accepted quantities against the net required order-line quantities.",
            "Determine whether all active order lines were completely accepted by the required delivery deadline.",
            "Maintain incomplete or disputed delivery outcomes until the relevant exceptions are resolved.",
        ],
        "exceptions": [
            "Do not infer acceptance solely from shipment dispatch status.",
            "Escalate missing proof of delivery or rejected material.",
            "Treat acceptance after the required deadline as late fulfilment for historical delivery-performance assessment.",
        ],
        "records": [
            "Outbound shipment line",
            "Delivery confirmation reference",
            "Delivery timestamp",
            "Delivered, accepted and rejected quantities",
            "Recipient reference",
            "Proof of delivery reference",
            "Delivery exception reason",
        ],
    },

    # --------------------------------------------------
    # OPERATIONAL MANAGEMENT
    # --------------------------------------------------

    {
        "id": "SOP-OPS-001",
        "title": "Order Delay Escalation",
        "owner": "Warehouse Operations Manager",
        "purpose": (
            "Identify potential fulfilment delays early "
            "and coordinate evidence-supported intervention."
        ),
        "responsibilities": [
            "The outbound coordinator monitors order deadlines.",
            "The stock team investigates allocation and coverage shortages.",
            "The operations supervisor reviews escalation decisions.",
        ],
        "procedure": [
            "Retrieve the customer call-off, required delivery deadline and current operational progress.",
            "Review incomplete allocations, stock coverage, pending picking tasks and dispatch status.",
            "Identify the outstanding material lines and relevant operational constraints.",
            "When available, review the historical ML risk estimate together with its snapshot timestamp.",
            "Treat model risk scores as supporting evidence rather than confirmed delivery outcomes.",
            "Prioritise investigation of high-priority orders with inadequate stock coverage or imminent deadlines.",
            "Assign follow-up actions and record the responsible operational owner.",
            "Communicate supported risks and revised expectations through authorised channels.",
            "Review the final delivery confirmation and record the actual outcome.",
        ],
        "exceptions": [
            "Do not present an old feature snapshot as current operational information.",
            "Escalate critical material shortages or unresolved blockers to the operations supervisor.",
            "Do not use an ML risk score as authority to bypass quality or inventory controls.",
            "Apply additional human review where model confidence or source evidence is insufficient.",
        ],
        "records": [
            "Call-off reference and delivery deadline",
            "Outstanding order lines",
            "Allocation and stock coverage indicators",
            "Picking and dispatch status",
            "Risk estimate and snapshot timestamp",
            "Escalation owner and follow-up actions",
        ],
    },

    {
        "id": "SOP-OPS-002",
        "title": "Material Shortage Management",
        "owner": "Materials Coordination Manager",
        "purpose": (
            "Investigate insufficient material availability "
            "and identify controlled resolution options."
        ),
        "responsibilities": [
            "The materials coordinator identifies shortages.",
            "Inventory control verifies recorded availability.",
            "Operational planning coordinates authorised resolution options.",
        ],
        "procedure": [
            "Identify the affected SKU and outstanding order-line quantity.",
            "Review warehouse inventory balances by location, batch and stock status.",
            "Distinguish physical on-hand stock from freely available stock.",
            "Identify active reservations, quality holds and unresolved stock discrepancies.",
            "Review outstanding inbound purchase order quantities and expected receipt information.",
            "Evaluate eligible alternative warehouse stock or approved replenishment options.",
            "Escalate required transfers, substitutions or procurement actions for authorisation.",
            "Monitor the shortage until sufficient eligible material is available or the requirement is formally revised.",
        ],
        "exceptions": [
            "Do not count expected inbound receipts as physically available stock.",
            "Do not substitute engineering components without the appropriate approval.",
            "Do not release restricted material to resolve a shortage without authorised disposition.",
        ],
        "records": [
            "Affected SKU and call-off line",
            "Outstanding required quantity",
            "Available and restricted stock quantities",
            "Relevant reservation references",
            "Outstanding purchase order information",
            "Approved resolution and responsible owner",
        ],
    },
]


# --------------------------------------------------
# Document generation
# --------------------------------------------------

def render_list(items, numbered=False):

    if numbered:

        return "\n".join(
            f"{index}. {item}"
            for index, item in enumerate(items, start=1)
        )

    return "\n".join(
        f"- {item}"
        for item in items
    )


def render_document(document):

    domain_code = document["id"].split("-")[1]

    domain = DOCUMENT_DOMAINS[domain_code]

    metadata = {

        "document_id": document["id"],

        "title": document["title"],

        "version": "1.0",

        "schema_version": DOCUMENT_SCHEMA_VERSION,

        "domain": domain_code,

        "department": domain,

        "owner": document["owner"],

        "effective_date": "2025-12-01",

        "classification": "SYNTHETIC_DEMONSTRATION",

        "synthetic": True,
    }

    # JSON metadata is deterministic and easy to parse.

    front_matter = json.dumps(
        metadata,
        indent=2,
        ensure_ascii=False,
    )

    sections = [

        f"---\n{front_matter}\n---",

        f"# {document['title']}",

        (
            "> Synthetic demonstration document. "
            "Not an authorised workplace procedure. "
            "Actual operational and safety decisions require "
            "approved site procedures and competent personnel."
        ),

        "## 1. Purpose and Scope\n\n"
        + document["purpose"],

        "## 2. Responsibilities\n\n"
        + render_list(document["responsibilities"]),

        "## 3. Operational Procedure\n\n"
        + render_list(
            document["procedure"],
            numbered=True,
        ),

        "## 4. Exception Handling and Escalation\n\n"
        + render_list(document["exceptions"]),

        "## 5. Required Records\n\n"
        + render_list(document["records"]),
    ]

    return "\n\n".join(sections) + "\n"


def main():

    ensure_rag_directories()

    identifiers = [
        document["id"]
        for document in DOCUMENTS
    ]

    if len(identifiers) != len(set(identifiers)):

        raise ValueError("Duplicate SOP identifiers")

    manifest = []

    print("\n========== SOP GENERATION ==========")

    for document in DOCUMENTS:

        content = render_document(document)

        filename = f"{document['id']}.md"

        path = SOP_DIR / filename

        payload = content.encode("utf-8")

        path.write_bytes(payload)

        manifest.append({

            "document_id": document["id"],

            "title": document["title"],

            "version": "1.0",

            "filename": filename,

            "sha256": hashlib.sha256(
                payload
            ).hexdigest(),

            "characters": len(content),

            "synthetic": True,
        })

        print(
            document["id"],
            "|",
            document["title"],
            "|",
            len(content),
            "characters",
        )

    manifest_path = SOP_DIR / "manifest.json"

    manifest_path.write_text(

        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False,
        ),

        encoding="utf-8",
    )

    print("\n========== KNOWLEDGE BASE SUMMARY ==========")

    print("Documents:", len(manifest))

    print("Domains:", len(DOCUMENT_DOMAINS))

    print("Content sections:", len(manifest) * 5)

    print(
        "Total characters:",
        sum(
            document["characters"]
            for document in manifest
        ),
    )

    print("Manifest:", manifest_path)

    print("\nSOP KNOWLEDGE BASE GENERATED")


if __name__ == "__main__":

    main()