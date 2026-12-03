# a file that cannot be a load: ctl_loads gets it as refused_at_ingest, bronze gets no rows
# - imported as utils.ingestion.refused_at_ingest: the dags folder is on the python path
# - raised by fetching the file, parsing it or checking it (utils.ingestion.ingest_file), its message the reason
# - not the refused state: that is a load that failed its data tests in audit
class RefusedAtIngest(Exception):
    pass
