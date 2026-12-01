"""Export a reviewed public execution snapshot from configured RPCs."""
import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from studio.reactive_public_evidence import SCHEMA, MAX_BYTES, STAGES, clean_plan, snapshot_receipt, summarize
from studio.reactive_evidence import NETWORKS, inspect_receipt

class Command(BaseCommand):
    help="Re-fetch three successful testnet receipts and export a correlated public snapshot. No transaction is sent."
    def add_arguments(self,parser):
        parser.add_argument("--kind",required=True,choices=("signal","incoming","outgoing"))
        for key in STAGES+tuple(s+"_contract" for s in STAGES)+("wallet","minimum","log_index"):
            parser.add_argument("--"+key.replace("_","-"),required=True)
        parser.add_argument("--output",required=True)
    def handle(self,*args,**options):
        try:
            plan=clean_plan({k:options[k] for k in STAGES+tuple(s+"_contract" for s in STAGES)+("kind","wallet","minimum","log_index")})
            raw={}
            snapshots={}
            for stage,chain,key in NETWORKS:
                url=os.getenv(key,"")
                if not url:
                    raise ValueError("RPC missing")
                result=inspect_receipt(url,chain,plan[stage],raw,stage)
                if result["status"]!="success":
                    raise ValueError("Receipt not successful")
                snapshots[stage]=snapshot_receipt(raw[stage],plan,stage)
            public_plan=dict(plan,minimum=str(plan["minimum"]),log_index=str(plan["log_index"]))
            manifest={"schema":SCHEMA,"execution":{"plan":public_plan,"receipts":snapshots}}
            summarize(manifest)
            encoded=json.dumps(manifest,indent=2)+"\n"
            if len(encoded.encode())>MAX_BYTES:
                raise ValueError("Snapshot too large")
            with Path(options["output"]).open("x",encoding="utf-8") as output:
                output.write(encoded)
        except Exception as exc:
            # Do not leak RPC URLs, provider credentials or raw remote payloads.
            raise CommandError("Evidence export failed; check configured networks, receipt parameters, correlation and unused output path.") from None
        self.stdout.write(self.style.SUCCESS("Public snapshot exported. Review it before committing; no live monitoring or finality claimed."))
