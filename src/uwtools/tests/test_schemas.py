"""
Granular tests of JSON Schema schemas.
"""

from datetime import UTC, date, datetime, timedelta
from functools import partial

from pytest import fixture, mark

from uwtools.tests.support import schema_validator, with_del, with_set
from uwtools.utils.time import to_datetime

# Fixtures


CDEPS_CONFIG = {
    "atm_in": {
        "base_file": "/path/to/atm.nml",
        "update_values": {
            "datm_nml": {
                "anomaly_forcing": "string",
                "bias_correct": "string",
                "datamode": "GFS",
                "export_all": True,
                "factorfn_data": "string",
                "factorfn_mesh": "string",
                "flds_co2": True,
                "flds_presaero": True,
                "flds_presndep": True,
                "flds_wiso": True,
                "flds_preso3": True,
                "iradsw": 1,
                "model_maskfile": "string",
                "model_meshfile": "string",
                "nx_global": 1,
                "ny_global": 1,
                "restfilm": "string",
                "skip_restart_read": True,
            },
        },
    },
    "atm_streams": {
        "streams": {
            "stream01": {
                "dtlimit": 1.5,
                "mapalgo": "string",
                "readmode": "single",
                "stream_data_files": ["string", "string"],
                "stream_data_variables": ["string", "string"],
                "stream_lev_dimname": "string",
                "stream_mesh_file": "string",
                "stream_offset": 1,
                "stream_vectors": ["u", "v"],
                "taxmode": "string",
                "tinterpalgo": "string",
                "yearAlign": 1,
                "yearFirst": 1,
                "yearLast": 1,
            }
        },
        "template_file": "/path/to/atm.jinja2",
    },
    "ocn_in": {
        "base_file": "/path/to/ocn.nml",
        "update_values": {
            "docn_nml": {
                "datamode": "string",
                "import_data_fields": "string",
                "model_maskfile": "string",
                "model_meshfile": "string",
                "nx_global": 1,
                "ny_global": 1,
                "restfilm": "string",
                "skip_restart_read": True,
                "sst_constant_value": 3.14,
            },
        },
    },
    "ocn_streams": {
        "streams": {
            "stream01": {
                "dtlimit": 1.5,
                "mapalgo": "string",
                "readmode": "single",
                "stream_data_files": ["string", "string"],
                "stream_data_variables": ["string", "string"],
                "stream_lev_dimname": "string",
                "stream_mesh_file": "string",
                "stream_offset": 1,
                "stream_vectors": ["u", "v"],
                "taxmode": "string",
                "tinterpalgo": "string",
                "yearAlign": 1,
                "yearFirst": 1,
                "yearLast": 1,
            }
        },
        "template_file": "/path/to/atm.jinja2",
    },
    "rundir": "/path/to/run/dir",
}


@fixture
def cdeps_config():
    return CDEPS_CONFIG


@fixture
def chgres_cube_config():
    return {
        "execution": {
            "executable": "chgres_cube",
        },
        "namelist": {
            "base_file": "/path",
            "update_values": {
                "config": {
                    "atm_core_files_input_grid": ["a1", "a2"],
                    "atm_files_input_grid": ["b1", "b2"],
                    "atm_tracer_files_input_grid": ["c1", "c2"],
                    "atm_weight_file": "d",
                    "convert_atm": True,
                    "convert_nst": True,
                    "convert_sfc": True,
                    "cycle_day": 1,
                    "cycle_hour": 2,
                    "cycle_mon": 3,
                    "cycle_year": 4,
                    "data_dir_input_grid": "e",
                    "external_model": "GFS",
                    "fix_dir_target_grid": "f",
                    "geogrid_file_input_grid": "g",
                    "grib2_file_input_grid": "h",
                    "halo_blend": 5,
                    "halo_bndy": 6,
                    "input_type": "grib2",
                    "lai_from_climo": True,
                    "minmax_vgfrc_from_climo": True,
                    "mosaic_file_input_grid": "i",
                    "mosaic_file_target_grid": "j",
                    "nsoill_out": 7,
                    "nst_files_input_grid": ["k1", "k2"],
                    "orog_dir_input_grid": "l",
                    "orog_dir_target_grid": "m",
                    "orog_files_input_grid": ["n1", "n2"],
                    "orog_files_target_grid": ["o1", "o2"],
                    "regional": 8,
                    "sfc_files_input_grid": ["p1", "p2"],
                    "sotyp_from_climo": True,
                    "tg3_from_soil": True,
                    "thomp_mp_climo_file": "q",
                    "tracers": ["r1", "r2"],
                    "tracers_input": ["s1", "s2"],
                    "varmap_file": "t",
                    "vcoord_file_target_grid": "u",
                    "vgfrc_from_climo": True,
                    "vgtyp_from_climo": True,
                    "wam_cold_start": True,
                    "wam_parm_file": "v",
                }
            },
            "validate": True,
        },
        "rundir": "/run",
    }


@fixture
def chgres_cube_prop():
    return partial(schema_validator, "chgres-cube", "properties", "chgres_cube", "properties")


@fixture
def ecflow_config():
    return {
        "ecflow": {
            "server": {"ECF_HOME": "/path/to/ecf"},
            "suitedef": {
                "suite_one": {
                    "task_two": {"script": {"body": "run.sh"}},
                    "families_two": {
                        "expand": {
                            "MEM": ["00", "06"],
                        },
                        "family_three": {},
                    },
                },
                "scheduler": "pbs",
            },
        },
    }


@fixture
def enkf_prop():
    return partial(schema_validator, "enkf", "properties", "enkf", "properties")


@fixture
def esg_grid_prop():
    return partial(schema_validator, "esg-grid", "properties", "esg_grid", "properties")


@fixture
def esg_namelist():
    return {
        "base_file": "/some/path",
        "update_values": {
            "regional_grid_nml": {
                "delx": 0.22,
                "dely": 0.22,
                "lx": -200,
                "ly": -130,
                "pazi": 0.0,
                "plat": 45.5,
                "plon": -100.5,
            },
        },
        "validate": True,
    }


@fixture
def fv3_prop():
    return partial(schema_validator, "fv3", "properties", "fv3", "properties")


@fixture
def global_equiv_resol_prop():
    return partial(
        schema_validator, "global-equiv-resol", "properties", "global_equiv_resol", "properties"
    )


@fixture
def gsi_prop():
    return partial(schema_validator, "gsi", "properties", "gsi", "properties")


@fixture
def ioda_prop():
    return partial(schema_validator, "ioda", "properties", "ioda", "properties")


@fixture
def jedi_prop():
    return partial(schema_validator, "jedi", "properties", "jedi", "properties")


@fixture
def make_hgrid_prop():
    return partial(schema_validator, "make-hgrid", "properties", "make_hgrid", "properties")


@fixture
def make_solo_mosaic_prop():
    return partial(
        schema_validator, "make-solo-mosaic", "properties", "make_solo_mosaic", "properties"
    )


@fixture
def mpas_prop():
    return partial(schema_validator, "mpas", "properties", "mpas", "properties")


@fixture
def mpas_init_prop():
    return partial(schema_validator, "mpas-init", "properties", "mpas_init", "properties")


@fixture
def mpas_streams():
    return {
        "stream-in": {
            "filename_template": "in.nc",
            "input_interval": "initial_only",
            "mutable": False,
            "type": "input",
        },
        "stream-out": {
            "filename_template": "out.nc",
            "output_interval": "1_00:00:00",
            "mutable": True,
            "type": "output",
        },
        "stream-inout": {
            "clobber_mode": "overwrite",
            "filename_interval": "output_interval",
            "filename_template": "output.$Y-$M-$D $h.$m.$s.nc",
            "files": ["f1", "f2"],
            "input_interval": "initial_only",
            "io_type": "netcdf4",
            "mutable": True,
            "output_interval": "6:00:00",
            "packages": "pkg",
            "precision": "double",
            "reference_time": "2014-01-01_00:00:00",
            "streams": ["s1", "s2"],
            "type": "input;output",
            "var_arrays": ["va1", "va2"],
            "var_structs": ["vs1", "vs2"],
            "vars": ["v1", "v2"],
        },
    }


MPASSIT_CONFIG = {
    "execution": {
        "executable": "/path/to/mpassit",
        "mpicmd": "srun",
    },
    "namelist": {
        "update_values": {
            "config": {
                "grid_file_input_grid": "x1.999.init.nc",
                "hist_file_input_grid": "/path/to/hist.nc",
                "diag_file_input_grid": "/path/to/diag.nc",
                "block_decomp_file": "/path/to/x1.999.graph.info.part.192",
                "is_regional": True,
                "output_file": "MPAS-A.out",
                "interp_diag": True,
                "interp_hist": True,
                "wrf_mod_vars": True,
                "esmf_log": False,
                "target_grid_type": "lambert",
                "nx": 180,
                "ny": 106,
                "dx": 30000.0,
                "dy": 30000.0,
                "ref_lat": 38.5,
                "ref_lon": -97.5,
                "truelat1": 38.5,
                "truelat2": 38.5,
                "stand_lon": -97.5,
            }
        },
        "validate": True,
    },
    "rundir": "/path/to/rundir",
}


@fixture
def mpassit_config():
    return MPASSIT_CONFIG


@fixture
def mpassit_prop():
    return partial(schema_validator, "mpassit", "properties", "mpassit", "properties")


@fixture
def sfc_climo_gen_prop():
    return partial(schema_validator, "sfc-climo-gen", "properties", "sfc_climo_gen", "properties")


@fixture
def schism_prop():
    return partial(schema_validator, "schism", "properties", "schism", "properties")


@fixture
def shave_prop():
    return partial(schema_validator, "shave", "properties", "shave", "properties")


@fixture
def ungrib_prop():
    return partial(schema_validator, "ungrib", "properties", "ungrib", "properties")


@fixture
def upp_prop():
    return partial(schema_validator, "upp", "properties", "upp", "properties")


@fixture
def ww3_prop():
    return partial(schema_validator, "ww3", "properties", "ww3", "properties")


# Helpers


def non_empty_dict(errors: list[str]) -> bool:
    return any(
        msg in errors
        for msg in [
            "{} does not have enough properties",  # jsonschema [4.18.0,4.20.*]
            "{} should be non-empty",  # jsonschema [4.21.0,?]
        ]
    )


def non_empty_list(errors: list[str]) -> bool:
    return any(msg in errors for msg in ["[] is too short", "[] should be non-empty"])


# batchargs


def test_schema_batchargs():
    errors = schema_validator("batchargs")
    # Basic correctness, only walltime is required:
    assert "'walltime' is a required property" in errors({})
    assert not errors({"walltime": "00:05:00"})
    # Managed properties are fine:
    assert not errors({"queue": "string", "walltime": "00:05:00"})
    # But so are unknown ones:
    assert not errors({"--foo": 42, "walltime": "00:05:00"})
    # It just has to be a map:
    assert "[] is not of type 'object'\n" in errors([])
    # The "threads" argument is not allowed: It will be propagated, if set, from execution.threads.
    assert "should not be valid" in errors({"threads": 4, "walltime": "00:05:00"})
    # Some keys require boolean values:
    for key in ["debug", "exclusive", "export"]:
        assert "is not of type 'boolean'\n" in errors({key: None})
    # Some keys require integer values:
    for key in ["cores", "nodes"]:
        assert "is not of type 'integer'\n" in errors({key: None})
    # Some keys require string values:
    for key in [
        "account",
        "clusters",
        "jobname",
        "memory",
        "partition",
        "queue",
        "rundir",
        "shell",
        "stderr",
        "stdout",
        "walltime",
    ]:
        assert "is not of type 'string'\n" in errors({key: None})


# cdeps


def test_schema_cdeps(cdeps_config):
    errors = schema_validator("cdeps", "properties", "cdeps")
    # Basic correctness:
    assert not errors(cdeps_config)
    # All top-level keys are optional:
    for key in ["atm_in", "atm_streams", "ocn_in", "ocn_streams"]:
        assert not errors(with_del(cdeps_config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(cdeps_config, "bar", "foo"))


def test_schema_cdeps_atm_in(cdeps_config):
    block = cdeps_config["atm_in"]
    errors = schema_validator("cdeps", "properties", "cdeps", "properties", "atm_in")
    # Namelist values must be of the correct types:
    nmlerr = lambda k, v: errors(with_set(block, v, "update_values", "datm_nml", k))
    # boolean:
    ks_boolean = [
        "export_all",
        "flds_co2",
        "flds_presaero",
        "flds_presndep",
        "flds_preso3",
        "flds_wiso",
        "skip_restart_read",
    ]
    for k in ks_boolean:
        assert "is not of type 'boolean'\n" in nmlerr(k, None)
    # integer:
    ks_integer = ["iradsw", "nx_global", "ny_global"]
    for k in ks_integer:
        assert "is not of type 'integer'\n" in nmlerr(k, None)
    # enum:
    ks_enum = ["datamode"]
    assert "is not one of" in nmlerr("datamode", None)
    # string:
    ks_string = [
        "anomaly_forcing",
        "bias_correct",
        "factorfn_data",
        "factorfn_mesh",
        "model_maskfile",
        "model_meshfile",
        "restfilm",
    ]
    for k in ks_string:
        assert "is not of type 'string'\n" in nmlerr(k, None)
    # All namelist keys are optional:
    for k in ks_boolean + ks_integer + ks_enum + ks_string:
        assert not errors(with_del(block, "update_values", "datm_nml", k))


@mark.parametrize("section", ["atm", "ocn"])
def test_schema_cdeps_nml_common(cdeps_config, section):
    block = cdeps_config[f"{section}_in"]
    errors = schema_validator("cdeps", "properties", "cdeps", "properties", f"{section}_in")
    # Either base_file or update_values is sufficient:
    for k in ["base_file", "update_values"]:
        assert not errors(with_del(block, k))
    # At least one is required:
    assert "is not valid" in errors(with_del(with_del(block, "base_file"), "update_values"))
    # The base_file value must be a string:
    assert "is not of type 'string'\n" in errors(with_set(block, 1, "base_file"))
    # The update_values.datm_nml value is required:
    assert f"'d{section}_nml' is a required property" in errors(
        with_del(block, "update_values", f"d{section}_nml")
    )
    # Additional namelists are not allowed:
    assert not errors(with_set(block, {}, "update_values", "another_namelist"))


def test_schema_cdeps_ocn_in(cdeps_config):
    block = cdeps_config["ocn_in"]
    errors = schema_validator("cdeps", "properties", "cdeps", "properties", "ocn_in")
    # Namelist values must be of the correct types:
    nmlerr = lambda k, v: errors(with_set(block, v, "update_values", "docn_nml", k))
    # boolean:
    ks_boolean = ["skip_restart_read"]
    for k in ks_boolean:
        assert "is not of type 'boolean'\n" in nmlerr(k, None)
    # integer:
    ks_integer = ["nx_global", "ny_global"]
    for k in ks_integer:
        assert "is not of type 'integer'\n" in nmlerr(k, None)
    # number:
    ks_number = ["sst_constant_value"]
    for k in ks_number:
        assert "is not of type 'number'\n" in nmlerr(k, None)
    # string:
    ks_string = [
        "datamode",
        "import_data_fields",
        "model_maskfile",
        "model_meshfile",
        "restfilm",
    ]
    for k in ks_string:
        assert "is not of type 'string'\n" in nmlerr(k, None)
    # All namelist keys are optional:
    for k in ks_boolean + ks_integer + ks_number + ks_string:
        assert not errors(with_del(block, "update_values", "docn_nml", k))


@mark.parametrize("section", ["atm", "ocn"])
def test_schema_cdeps_streams(cdeps_config, section):
    block = cdeps_config[f"{section}_streams"]
    errors = schema_validator("cdeps", "properties", "cdeps", "properties", f"{section}_streams")
    # Both top-level keys are required:
    for k in ["streams", "template_file"]:
        assert f"'{k}' is a required property" in errors(with_del(block, k))
    # Correctly-named stream blocks are ok:
    for n in range(1, 10):
        assert not errors(with_set(block, block["streams"]["stream01"], "streams", f"stream0{n}"))
    # Arbitrarily-named stream blocks are not allowed:
    assert "does not match any of the regexes" in errors(with_set(block, {}, "streams", "foo"))
    # template_file must be a string:
    assert "is not of type 'string'\n" in errors(with_set(block, 1, "template_file"))
    # Values must be of the correct types:
    valerr = lambda k, v: errors(with_set(block, v, "streams", "stream01", k))
    # enum:
    ks_enum = ["readmode"]
    assert "is not one of" in valerr("readmode", None)
    # integer:
    ks_integer = ["stream_offset", "yearAlign", "yearFirst", "yearLast"]
    for k in ks_integer:
        assert "is not of type 'integer'\n" in valerr(k, None)
    # number:
    ks_number = ["dtlimit"]
    for k in ks_number:
        assert "is not of type 'number'\n" in valerr(k, None)
    # string:
    ks_string = ["mapalgo", "stream_lev_dimname", "stream_mesh_file", "taxmode", "tinterpalgo"]
    for k in ks_string:
        assert "is not of type 'string'\n" in valerr(k, None)
    # string arrays:
    ks_string_array = ["stream_data_files", "stream_data_variables"]
    for k in ks_string_array:
        assert "is not of type 'array'\n" in valerr(k, None)
        assert "is not of type 'string'\n" in valerr(k, [1])
    # string or string array:
    ks_string_or_string_array = ["stream_vectors"]
    for k in ks_string_or_string_array:
        assert "is not of type 'array', 'string'\n" in valerr(k, None)
        assert "is not of type 'string'\n" in valerr(k, [1])
    # All keys are required:
    for k in ks_enum + ks_integer + ks_number + ks_string + ks_string_array:
        assert "is a required property" in errors(with_del(block, "streams", "stream01", k))


# chgres-cube


def test_schema_chgres_cube(chgres_cube_config):
    errors = schema_validator("chgres-cube", "properties", "chgres_cube")
    # Basic correctness:
    assert not errors(chgres_cube_config)
    # Some top-level keys are required:
    for key in ("execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(chgres_cube_config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**chgres_cube_config, "foo": "bar"})
    # "rundir" must be present, and must be a string:
    assert "'rundir' is a required property" in errors(with_del(chgres_cube_config, "rundir"))
    assert "is not of type 'string'\n" in errors(with_set(chgres_cube_config, None, "rundir"))


def test_schema_chgres_cube_namelist(chgres_cube_config, chgres_cube_prop):
    namelist = chgres_cube_config["namelist"]
    errors = chgres_cube_prop("namelist")
    # Just base_file is ok:
    assert not errors(with_del(namelist, "update_values"))
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors(with_set(namelist, 42, "base_file"))
    # Just update_values is ok:
    assert not errors(with_del(namelist, "base_file"))
    # config is required with update_values:
    assert "'config' is a required property" in errors(
        with_del(namelist, "update_values", "config")
    )
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_chgres_cube_namelist_update_values(chgres_cube_config, chgres_cube_prop):
    config = chgres_cube_config["namelist"]["update_values"]["config"]
    errors = chgres_cube_prop("namelist", "properties", "update_values", "properties", "config")
    # Some entries are required:
    for key in ["mosaic_file_target_grid", "vcoord_file_target_grid"]:
        assert "is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # Namelist values must be of the correct type:
    # boolean:
    for key in [
        "convert_atm",
        "convert_nst",
        "convert_sfc",
        "lai_from_climo",
        "minmax_vgfrc_from_climo",
        "sotyp_from_climo",
        "tg3_from_soil",
        "vgfrc_from_climo",
        "vgtyp_from_climo",
        "wam_cold_start",
    ]:
        assert "not of type 'boolean'" in errors(with_set(config, None, key))
    # integer:
    for key in [
        "cycle_day",
        "cycle_hour",
        "cycle_mon",
        "cycle_year",
        "halo_blend",
        "halo_bndy",
        "nsoill_out",
        "regional",
    ]:
        assert "not of type 'integer'" in errors(with_set(config, None, key))
    # string:
    for key in [
        "atm_weight_file",
        "data_dir_input_grid",
        "fix_dir_target_grid",
        "geogrid_file_input_grid",
        "grib2_file_input_grid",
        "mosaic_file_input_grid",
        "mosaic_file_target_grid",
        "orog_dir_input_grid",
        "orog_dir_target_grid",
        "thomp_mp_climo_file",
        "varmap_file",
        "varmap_file",
        "vcoord_file_target_grid",
        "wam_parm_file",
    ]:
        assert "not of type 'string'" in errors(with_set(config, None, key))
    # string or array of string:
    for key in [
        "atm_core_files_input_grid",
        "atm_files_input_grid",
        "atm_tracer_files_input_grid",
        "nst_files_input_grid",
        "orog_files_input_grid",
        "orog_files_target_grid",
        "sfc_files_input_grid",
    ]:
        assert "is not of type 'array', 'string'\n" in errors(with_set(config, None, key))
        assert "is not of type 'string'\n" in errors(with_set(config, [1, 2, 3], key))
        assert not errors(with_set(config, ["foo", "bar", "baz"], key))


# ecflow


def test_schema_ecflow(ecflow_config):
    config = ecflow_config
    errors = schema_validator("ecflow")
    # Basic spec:
    assert not errors(config)
    # A config with just one of the top-level keys is fine:
    for key in config["ecflow"]:
        assert not errors(with_del(config, "ecflow", key))
    # But at least one is required:
    assert "is not valid" in errors({"ecflow": {}})


def test_schema_ecflow_server():
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "server")
    err = lambda k, v: errors({"ECF_HOME": "/path/to/ecf", k: v})
    # Basic spec:
    assert not errors({"ECF_HOME": "/path/to/ecf"})
    # ECF_HOME is required:
    assert "'ECF_HOME' is a required property" in errors({})
    # Additional properties are not allowed:
    assert "Additional properties are not allowed" in err("ECF_BOGUS", "x")
    # These values must be strings:
    ks_string = [
        "ECF_CHECK",
        "ECF_CHECKOLD",
        "ECF_CUSTOM_PASSWD",
        "ECF_HOME",
        "ECF_JOB_CMD",
        "ECF_KILL_CMD",
        "ECF_LISTS",
        "ECF_LOG",
        "ECF_PASSWD",
        "ECF_STATUS_CMD",
        "ECF_URL",
        "ECF_URL_BASE",
        "ECF_URL_CMD",
    ]
    for k in ks_string:
        assert "is not of type 'string'\n" in err(k, 42)
    # These values must be integers >= 1:
    for k in ["ECF_CHECKINTERVAL", "ECF_INTERVAL"]:
        assert "is not of type 'integer'\n" in err(k, "x")
        assert "is less than the minimum of 1" in err(k, 0)
        assert not err(k, 1)
    # These values must be integers >= 0:
    for k in ["ECF_PRUNE_NODE_LOG", "ECF_TASK_THRESHOLD"]:
        assert "is not of type 'integer'\n" in err(k, "x")
        assert "is less than the minimum of 0" in err(k, -1)
        assert not err(k, 0)
    # ECF_CHECKMODE is constrained to an enum:
    assert "is not one of" in err("ECF_CHECKMODE", "bad")
    assert not err("ECF_CHECKMODE", "CHECK_ON_TIME")
    # ECF_MICRODEF must be a single character:
    assert "is not of type 'string'\n" in err("ECF_MICRODEF", 1)
    assert "should be non-empty" in err("ECF_MICRODEF", "")
    assert "is too long" in err("ECF_MICRODEF", "ab")
    assert not err("ECF_MICRODEF", "%")


def test_schema_ecflow_suitedef(ecflow_config):
    config = ecflow_config["ecflow"]["suitedef"]
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "suitedef")
    # Basic spec:
    assert not errors(config)
    # No top-level keys are required:
    assert not errors({})


def test_schema_ecflow_suitedef_clock():
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "suitedef")
    # clock is accepted on a suite, constrained to an enum:
    assert not errors({"suite_s": {"clock": "real"}})
    assert not errors({"suite_s": {"clock": "hybrid"}})
    assert not errors({"suites_s": {"expand": {"MEM": ["1"]}, "clock": "real"}})
    assert "'bogus' is not one of" in errors({"suite_s": {"clock": "bogus"}})
    # clock is suite-only: it is rejected on families and tasks:
    assert "is not valid under any of the given schemas" in errors(
        {"suite_s": {"family_f": {"clock": "real"}}}
    )
    assert "is not valid under any of the given schemas" in errors(
        {"suite_s": {"task_t": {"script": {"body": "run.sh"}, "clock": "real"}}}
    )


def test_schema_ecflow_suitedef_family__nested():
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "suitedef")
    config = {
        "suites_a": {
            "family_a": {"families_a{{ ec.var }}": {"family_b": {}, "expand": {"MEM": [1, 2]}}},
            "expand": {
                "MEMBER": ["00", "06"],
            },
        }
    }
    assert not errors(config)
    # Ensure that the required "expand" key is present:
    assert "'expand' is a required property" in errors(with_del(config, "suites_a", "expand"))


def test_schema_ecflow_suitedef_refs_addons_autoarchive():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Either days or time is accepted:
    assert not errors({"autoarchive": {"days": 2}})
    assert not errors({"autoarchive": {"days": 2, "idle": True}})
    assert not errors({"autoarchive": {"time": "03:00"}})
    assert not errors({"autoarchive": {"time": "+01:30", "relative": True, "idle": True}})
    # Exactly one of days/time is required:
    assert "is valid under each of" in errors({"autoarchive": {"days": 2, "time": "03:00"}})
    assert "is not valid under any of the given schemas" in errors({"autoarchive": {}})
    # days must be a non-negative integer:
    assert "is less than the minimum of 0" in errors({"autoarchive": {"days": -1}})
    assert "is not of type 'integer'" in errors({"autoarchive": {"days": "2"}})
    # time must match HH:MM, optionally prefixed with '+':
    assert "does not match" in errors({"autoarchive": {"time": "3pm"}})
    # relative and idle must be booleans:
    assert "is not of type 'boolean'" in errors({"autoarchive": {"days": 2, "idle": "yes"}})
    assert "is not of type 'boolean'" in errors({"autoarchive": {"time": "03:00", "relative": 1}})
    # Additional properties are not allowed:
    assert "Additional properties are not allowed" in errors({"autoarchive": {"days": 2, "bad": 1}})


def test_schema_ecflow_suitedef_refs_addons_autocancel():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Either days or time is accepted:
    assert not errors({"autocancel": {"days": 3}})
    assert not errors({"autocancel": {"time": "02:00"}})
    assert not errors({"autocancel": {"time": "+02:00", "relative": True}})
    # Exactly one of days/time is required:
    assert "is valid under each of" in errors({"autocancel": {"days": 3, "time": "02:00"}})
    assert "is not valid under any of the given schemas" in errors({"autocancel": {}})
    # days must be a non-negative integer:
    assert "is less than the minimum of 0" in errors({"autocancel": {"days": -1}})
    # time must match HH:MM, optionally prefixed with '+':
    assert "does not match" in errors({"autocancel": {"time": "3pm"}})
    # relative must be a boolean:
    assert "is not of type 'boolean'" in errors({"autocancel": {"time": "02:00", "relative": 1}})
    # autocancel has no idle flag, and additional properties are not allowed:
    assert "Additional properties are not allowed" in errors(
        {"autocancel": {"days": 3, "idle": True}}
    )


def test_schema_ecflow_suitedef_refs_addons_complete():
    errors = schema_validator("ecflow", "$defs", "addons")
    # An expression string is accepted:
    assert not errors({"complete": "wait:data"})
    # It must be a string:
    assert "is not of type 'string'" in errors({"complete": True})


def test_schema_ecflow_suitedef_refs_addons_cron():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Each item is a time string or a mapping with a required time:
    assert not errors({"cron": ["14:00"]})
    assert not errors({"cron": ["00:00 20:00 00:30"]})
    assert not errors(
        {
            "cron": [
                {"time": "14:00", "days_of_week": [1, 3, 5], "days_of_month": [1], "months": [6]}
            ]
        }
    )
    # It's a non-empty list:
    assert "[] should be non-empty" in errors({"cron": []})
    # Mapping items require a time:
    assert "is not valid under any of the given schemas" in errors(
        {"cron": [{"days_of_week": [1]}]}
    )
    # Day/month filters are range-checked:
    assert "is not valid under any of the given schemas" in errors(
        {"cron": [{"time": "14:00", "days_of_week": [7]}]}
    )
    # Additional properties are not allowed on mapping items:
    assert "is not valid under any of the given schemas" in errors(
        {"cron": [{"time": "14:00", "bad": 1}]}
    )


def test_schema_ecflow_suitedef_refs_addons_date():
    errors = schema_validator("ecflow", "$defs", "addons")
    # A non-empty list of day.month.year strings, each field optionally wildcarded:
    assert not errors({"date": ["1.*.*"]})
    assert not errors({"date": ["31.12.2026", "*.*.*"]})
    # It's a non-empty list:
    assert "[] should be non-empty" in errors({"date": []})
    # Values must match the date pattern:
    assert "does not match" in errors({"date": ["not-a-date"]})


def test_schema_ecflow_suitedef_refs_addons_day():
    errors = schema_validator("ecflow", "$defs", "addons")
    # A non-empty list of weekday names:
    assert not errors({"day": ["monday"]})
    assert not errors({"day": ["monday", "friday"]})
    # It's a non-empty list:
    assert "[] should be non-empty" in errors({"day": []})
    # Values are constrained to an enum:
    assert "'funday' is not one of" in errors({"day": ["funday"]})


def test_schema_ecflow_suitedef_refs_addons_defstatus():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    assert not errors({"defstatus": "suspended"})
    assert "'halted' is not one of" in errors({"defstatus": "halted"})


def test_schema_ecflow_suitedef_refs_addons_events():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    assert not errors({"events": [[1, "sim_complete"]]})
    assert not errors({"events": [1, "sim_complete"]})
    assert not errors({"events": [1, 2, 3]})
    assert not errors({"events": ["sim_complete", "post_done", "arch_done"]})
    # Must be one of the specified patterns:
    assert "is not valid under any of the given schemas" in errors(
        {"events": [["sim_complete", 2]]}
    )


def test_schema_ecflow_suitedef_refs_addons_inlimits():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Supports one of four categories:
    assert not errors({"inlimits": [["max_members"]]})
    assert not errors({"inlimits": [["max_members", "/suite/limit"]]})
    assert not errors(
        {"inlimits": [["max_members", "/suite/limit", 10], ["max_procs", "/other/limit"]]}
    )
    assert not errors({"inlimits": [["max_members", "/suite/limit", 10, True]]})
    # Exactly one is required:
    assert "['max_members', 2] is not valid under any of the given schemas" in errors(
        {"inlimits": [["max_members", 2]]}
    )
    assert "{} is not of type 'array'" in errors({"inlimits": {}})
    assert "[] should be non-empty" in errors({"inlimits": []})


def test_schema_ecflow_suitedef_refs_addons_labels():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Allows for a list of 2-lists:
    assert not errors({"labels": [["info", "running"], ["progress", "75%"]]})
    # List must contain 2-item lists:
    assert "'info' is not of type 'array'" in errors({"labels": ["info", "running"]})
    assert "['info'] is too short" in errors({"labels": [["info"]]})
    assert "[] should be non-empty" in errors({"labels": []})


def test_schema_ecflow_suitedef_refs_addons_late():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    assert not errors({"late": {"active": "00:15", "complete": "+02:00", "submitted": "20:00"}})


def test_schema_ecflow_suitedef_refs_addons_limits():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    assert not errors({"limits": [["max_tasks", 10], ["max_procs", 8]]})
    # It's a list of lists:
    assert "'max_tasks' is not of type 'array'" in errors({"limits": ["max_tasks"]})
    assert "[] should be non-empty" in errors({"limits": []})


def test_schema_ecflow_suitedef_refs_addons_meters():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    assert not errors({"meters": [["progress", 0, 100], ["step", 0, 10]]})
    # It's a list of lists:
    assert "'progress' is not valid under any of the given schemas" in errors(
        {"meters": ["progress"]}
    )
    assert "[] should be non-empty" in errors({"meters": []})


@mark.parametrize(
    ("top_level", "start", "end"),
    [
        ("repeat_date", "2026-01-01", "2026-01-02T00:00:00"),
        ("repeat_date", "2026-01-01 00:00:00", "2026-01-02 00:00:00"),
        ("repeat_date", date(2026, 1, 1), date(2026, 1, 2)),
        ("repeat_date", datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)),
        ("repeat_int", 20260101, 20260102),
    ],
)
def test_schema_ecflow_suitedef_refs_addons_repeat__bounds(top_level, start, end):
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    config = {"variable": "MEMBER", "start": start, "end": end}
    assert not errors({top_level: config})
    with_step = {**config, "step": 2}
    assert not errors({top_level: with_step})
    # All top-level keys are required:
    for key in ("end", "start", "variable"):
        assert f"'{key}' is a required property" in errors({top_level: with_del(config, key)})
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        {top_level: {**config, "bad_key": "bad_value"}}
    )


@mark.parametrize("top_level", ["repeat_enumerated", "repeat_string"])
def test_schema_ecflow_suitedef_refs_addons_repeat__lists(top_level):
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    config = {"variable": "CYCLE", "list": ["20270104", "20270204"]}
    assert not errors({top_level: config})
    # All top-level keys are required:
    for key in ("variable", "list"):
        assert f"'{key}' is a required property" in errors({top_level: with_del(config, key)})
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        {top_level: {**config, "bad_key": "bad_value"}}
    )


@mark.parametrize("key", ["end", "start"])
def test_schema_ecflow_suitedef_refs_addons_repeat_date__rejects_integer(key):
    errors = schema_validator("ecflow", "$defs", "addons")
    config = {"variable": "YMD", "start": "2026-01-01", "end": "2026-01-02"}
    assert "is not of type 'date', 'datetime', 'string'" in errors(
        {"repeat_date": with_set(config, 20260101, key)}
    )


@mark.parametrize(
    "items",
    [
        ["2027-01-04", "2027-02-04T00:00:00", "2027-03-04 00:00:00"],
        [date(2027, 1, 4), date(2027, 2, 4)],
        [datetime(2027, 1, 4, tzinfo=UTC), datetime(2027, 2, 4, tzinfo=UTC)],
    ],
)
def test_schema_ecflow_suitedef_refs_addons_repeat_datelist(items):
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    config = {"variable": "CYCLE", "list": items}
    assert not errors({"repeat_datelist": config})
    # All top-level keys are required:
    for key in ("variable", "list"):
        assert f"'{key}' is a required property" in errors(
            {"repeat_datelist": with_del(config, key)}
        )
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        {"repeat_datelist": {**config, "bad_key": "bad_value"}}
    )


def test_schema_ecflow_suitedef_refs_addons_repeat_datelist__rejects_integer():
    errors = schema_validator("ecflow", "$defs", "addons")
    config = {"variable": "CYCLE", "list": ["2027-01-04", 20270204]}
    assert "is not of type 'date', 'datetime', 'string'" in errors({"repeat_datelist": config})


@mark.parametrize(
    ("start", "end"),
    [
        ("2026-01-01", "2026-01-02T12:30:00"),
        ("2026-01-01 06:00:00", "2026-01-02 12:30:00"),
        (date(2026, 1, 1), date(2026, 1, 2)),
        (datetime(2026, 1, 1, 12, tzinfo=UTC), datetime(2026, 1, 2, 12, 30, tzinfo=UTC)),
    ],
)
def test_schema_ecflow_suitedef_refs_addons_repeat_datetime(start, end):
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    config = {"variable": "CYCLE", "start": start, "end": end}
    assert not errors({"repeat_datetime": config})
    with_step = {**config, "step": "02:00:00"}
    assert not errors({"repeat_datetime": with_step})
    # All top-level keys except step are required:
    for key in ("end", "start", "variable"):
        assert f"'{key}' is a required property" in errors(
            {"repeat_datetime": with_del(config, key)}
        )
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        {"repeat_datetime": {**config, "bad_key": "bad_value"}}
    )


@mark.parametrize("key", ["end", "start"])
def test_schema_ecflow_suitedef_refs_addons_repeat_datetime__rejects_compact(key):
    errors = schema_validator("ecflow", "$defs", "addons")
    config = {"variable": "CYCLE", "start": "2026-01-01", "end": "2026-01-02"}
    assert "does not match" in errors({"repeat_datetime": with_set(config, "20260101T120000", key)})


@mark.parametrize(
    ("step", "ok"),
    [
        ("0:00:01", True),
        ("00:30:00", True),
        ("1:00:00", True),
        ("24:00:00", True),
        ("100:30:00", True),
        ("00:120:00", True),
        ("0:0:90", True),
        ("01:60:00", True),
        ("01:00:60", True),
        ("1:2:3", True),
        ("0:00:00", False),
        ("000:00:00", False),
        ("0:0:0", False),
        ("01:00", False),
        ("-1:00:00", False),
        ("1.5:00:00", False),
        (3600, False),
        (timedelta(hours=6), True),
        (timedelta(hours=100, minutes=30), True),
    ],
)
def test_schema_ecflow_suitedef_refs_addons_repeat_datetime__step(ok, step):
    errors = schema_validator("ecflow", "$defs", "addons")
    config = {"variable": "CYCLE", "start": "2026-01-01", "end": "2026-01-02", "step": step}
    assert not errors({"repeat_datetime": config}) if ok else errors({"repeat_datetime": config})


def test_schema_ecflow_suitedef_refs_addons_repeat_day():
    errors = schema_validator("ecflow", "$defs", "addons")
    # Basic spec:
    config = {"step": 2}
    assert not errors({"repeat_day": config})
    # step is a required top-level key:
    assert "'step' is a required property" in errors({"repeat_day": with_del(config, "step")})
    assert "Additional properties are not allowed" in errors(
        {"repeat_day": {**config, "bad_key": "bad_value"}}
    )


def test_schema_ecflow_suitedef_refs_addons_time():
    errors = schema_validator("ecflow", "$defs", "addons")
    # A non-empty list of ecFlow time strings (single, relative, or series):
    assert not errors({"time": ["03:45"]})
    assert not errors({"time": ["+01:30"]})
    assert not errors({"time": ["00:00 20:00 00:30"]})
    assert not errors({"time": ["04:00", "16:00"]})
    # It's a non-empty list:
    assert "[] should be non-empty" in errors({"time": []})
    # Values must match the time pattern:
    assert "does not match" in errors({"time": ["3pm"]})


def test_schema_ecflow_suitedef_refs_addons_today():
    errors = schema_validator("ecflow", "$defs", "addons")
    # A non-empty list of ecFlow time strings (single, relative, or series):
    assert not errors({"today": ["09:30"]})
    assert not errors({"today": ["+00:15"]})
    assert not errors({"today": ["00:00 20:00 00:30"]})
    # It's a non-empty list:
    assert "[] should be non-empty" in errors({"today": []})
    # Values must match the time pattern:
    assert "does not match" in errors({"today": ["3pm"]})


def test_schema_ecflow_suitedef_refs_families_expander():
    errors = schema_validator(
        "ecflow", "$defs", "nodecontainer", "patternProperties", "^families_.+$"
    )
    # Basic spec:
    config = {"expand": {"MEM": ["01", "02"]}, "family_member": {}}
    assert not errors(config)
    # expand is a required top-level key:
    assert "'expand' is a required property" in errors(with_del(config, "expand"))
    # expand requires at least one variable/list pair:
    assert "'01' is not of type 'array'" in errors({**config, "expand": {"MEM": "01"}})
    assert "{} should be non-empty" in errors({**config, "expand": {}})
    # Extra properties are not allowed:
    assert "is not valid under any of the given schemas" in errors(
        {**config, "bad_key": "bad_value"}
    )
    # addon properties (e.g., trigger) are valid siblings:
    assert not errors({**config, "trigger": "task_setup == complete"})


def test_schema_ecflow_suitedef_refs_task_expander():
    errors = schema_validator("ecflow", "$defs", "nodecontainer", "patternProperties", "^tasks_.+$")
    # Basic spec:
    config = {
        "expand": {"MEM": ["01", "02"]},
        "script": {"body": "run.sh"},
    }
    assert not errors(config)
    # expand is a required top-level key:
    assert "'expand' is a required property" in errors(with_del(config, "expand"))
    # expand requires at least one variable/list pair:
    assert "'01' is not of type 'array'" in errors({**config, "expand": {"MEM": "01"}})
    assert "{} should be non-empty" in errors({**config, "expand": {}})
    # Extra properties are not allowed:
    assert "is not valid under any of the given schemas" in errors(
        {**config, "bad_key": "bad_value"}
    )
    # addon properties (e.g., trigger) are valid siblings:
    assert not errors({**config, "trigger": "task_setup == complete"})
    # script is required (taskcontainer is applied within tasks_* expanders):
    assert "'script' is a required property" in errors(with_del(config, "script"))
    # script may be a string:
    assert not errors({**config, "script": "/path/to/a.ecf"})
    # script as an object without body is invalid:
    assert "is not valid under any of the given schemas" in errors(with_set(config, {}, "script"))
    # script rejects unknown keys:
    assert "is not valid under any of the given schemas" in errors(
        with_set(config, "x", "script", "extra")
    )


def test_schema_ecflow_suitedef_refs_nodecontainer_family():
    errors = schema_validator(
        "ecflow", "$defs", "nodecontainer", "patternProperties", "^family_.+$"
    )
    # Basic spec:
    config = {"task_one": {"script": {"body": "run.sh"}}}
    assert not errors(config)
    # Extra properties are not allowed:
    assert "is not valid under any of the given schemas" in errors(
        {**config, "bad_key": "bad_value"}
    )
    # addon properties are valid siblings:
    assert not errors({**config, "defstatus": "suspended"})


def test_schema_ecflow_suitedef_refs_nodecontainer_task():
    errors = schema_validator("ecflow", "$defs", "nodecontainer", "patternProperties", "^task_.+$")
    # Basic spec:
    config = {"script": {"body": "run.sh"}}
    assert not errors(config)
    # Extra properties are not allowed:
    assert "is not valid under any of the given schemas" in errors(
        {**config, "bad_key": "bad_value"}
    )
    # addon properties are valid siblings:
    assert not errors({**config, "defstatus": "suspended"})


def test_schema_ecflow_suitedef_refs_familycontainer():
    errors = schema_validator("ecflow", "$defs", "familycontainer")
    # Basic spec:
    config = {"family_one": {}, "vars": {"MEMBER": "00", "LEAD": "006"}}
    assert not errors(config)
    # Note: expected to allow additional properties since it's used to compose higher-level refs.


def test_schema_ecflow_suitedef_refs_nodecontainer():
    errors = schema_validator("ecflow", "$defs", "nodecontainer")
    # Basic spec:
    config = {"family_one": {}, "vars": {"MEMBER": "00", "LEAD": "006"}}
    assert not errors(config)
    # Note: expected to allow additional properties since it's used to compose higher-level refs.


def test_schema_ecflow_suitedef_refs_taskcontainer():
    errors = schema_validator("ecflow", "$defs", "taskcontainer")
    # Basic spec:
    config = {
        "script": {"body": "run.sh"},
        "vars": {"MEMBER": "00", "LEAD": "006"},
    }
    assert not errors(config)
    # Note: expected to allow additional properties since it's used to compose higher-level refs.


def test_schema_ecflow_suitedef_refs_taskcontainer_script():
    errors = schema_validator("ecflow", "$defs", "taskcontainer")
    # Basic spec:
    config = {"script": {"body": "run.sh", "includes": {"entry": ["head.h"]}}}
    assert not errors(config)
    # script may be a string:
    assert not errors({"script": "/path/to/a.ecf"})
    # script as an object without body is invalid:
    assert "is not valid under any of the given schemas" in errors(
        with_del(config, "script", "body")
    )
    assert "is not valid under any of the given schemas" in errors(
        with_set(config, 2, "script", "extra")
    )


def test_schema_ecflow_suitedef_scheduler():
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "suitedef")
    # Valid schedulers:
    for sched in ("lsf", "pbs", "slurm"):
        assert not errors({"scheduler": sched})
    # Unknown scheduler fails:
    assert "'torque' is not one of" in errors({"scheduler": "torque"})


def test_schema_ecflow_suitedef_extern():
    errors = schema_validator("ecflow", "properties", "ecflow", "properties", "suitedef")
    # extern is a list of strings:
    assert not errors({"extern": ["/other/suite/task"]})
    # Non-string items fail:
    assert "is not of type 'string'" in errors({"extern": [123]})
    # Must be a list (not a scalar):
    assert "is not of type 'array'" in errors({"extern": "/other/suite/task"})


def test_schema_ecflow_suitedef_script():
    errors = schema_validator(
        "ecflow",
        "$defs",
        "taskcontainer",
        "allOf",
        1,
        "properties",
        "script",
    )
    # script may be a string:
    assert not errors("/path/to/a.ecf")
    # script may be an object with body:
    assert not errors({"body": "run.sh"})
    # script as object with optional keys is valid:
    assert not errors(
        {
            "batchargs": {"walltime": "00:30:00"},
            "body": "run.sh",
            "includes": {"entry": ["head.h"], "exit": ["tail.h"]},
            "manual": "This is the manual",
        }
    )
    # An invalid value matches neither oneOf option:
    for val in [{}, 42, {"body": "run.sh", "extra": "x"}]:
        assert "is not valid under any of the given schemas" in errors(val)


def test_schema_ecflow_suitedef_script_object():
    errors = schema_validator(
        "ecflow",
        "$defs",
        "taskcontainer",
        "allOf",
        1,
        "properties",
        "script",
        "oneOf",
        1,
    )
    # Basic spec:
    assert not errors({"body": "run.sh"})
    # body is required:
    assert "'body' is a required property" in errors({})
    # body must be a string:
    assert "is not of type 'string'" in errors({"body": 42})
    # Unknown keys are not allowed:
    assert "Additional properties are not allowed" in errors({"body": "run.sh", "extra": "x"})
    # Optional keys are valid:
    assert not errors(
        {
            "batchargs": {"walltime": "00:30:00"},
            "body": "run.sh",
            "includes": {"entry": ["head.h"], "exit": ["tail.h"]},
            "manual": "This is the manual",
        }
    )
    # includes with only entry is valid:
    assert not errors({"body": "run.sh", "includes": {"entry": ["head.h"]}})
    # includes with only exit is valid:
    assert not errors({"body": "run.sh", "includes": {"exit": ["tail.h"]}})
    # includes with no sub-keys is valid:
    assert not errors({"body": "run.sh", "includes": {}})
    # includes rejects unknown keys:
    assert "Additional properties are not allowed" in errors(
        {"body": "run.sh", "includes": {"bad": ["x"]}}
    )
    # includes.entry must be an array:
    assert "is not of type 'array'" in errors({"body": "run.sh", "includes": {"entry": "head.h"}})
    # includes.entry items must be strings:
    assert "is not of type 'string'" in errors({"body": "run.sh", "includes": {"entry": [42]}})
    # includes.exit must be an array:
    assert "is not of type 'array'" in errors({"body": "run.sh", "includes": {"exit": "tail.h"}})
    # includes.exit items must be strings:
    assert "is not of type 'string'" in errors({"body": "run.sh", "includes": {"exit": [42]}})


def test_schema_ecflow_suitedef_refs_vars():
    errors = schema_validator("ecflow", "$defs", "vars")
    err = lambda k, v: errors({k: v})
    # Non-ECF_ keys are accepted with any value type:
    assert not errors({"MY_VAR": "hello", "count": 42, "flag": True})
    # Unknown ECF_ keys are rejected:
    assert "does not match any of the regexes" in err("ECF_BOGUS", "x")
    # These values must be strings:
    ks_string = [
        "ECF_CHECK",
        "ECF_CHECKINTERVAL",
        "ECF_CHECKMODE",
        "ECF_CHECKOLD",
        "ECF_CLOCK",
        "ECF_CUSTOM_PASSWD",
        "ECF_DUMMY_TASK",
        "ECF_EXTN",
        "ECF_FILES",
        "ECF_HOME",
        "ECF_INCLUDE",
        "ECF_JOB",
        "ECF_JOBOUT",
        "ECF_JOB_CMD",
        "ECF_KILL_CMD",
        "ECF_LISTS",
        "ECF_LOG",
        "ECF_NAME",
        "ECF_NODE",
        "ECF_OUT",
        "ECF_PASS",
        "ECF_PASSWD",
        "ECF_RID",
        "ECF_SCRIPT",
        "ECF_STATUS_CMD",
        "ECF_URL",
        "ECF_URL_BASE",
        "ECF_URL_CMD",
    ]
    for k in ks_string:
        assert "is not of type 'string'\n" in err(k, 42)
        assert not err(k, "value")
    # These values must be integers >= 1:
    for k in ["ECF_INTERVAL", "ECF_JULIAN", "ECF_PORT", "ECF_TRIES", "ECF_TRYNO"]:
        assert "is not of type 'integer'\n" in err(k, "x")
        assert "is less than the minimum of 1" in err(k, 0)
        assert not err(k, 1)
    # ECF_MICRO must be a single character:
    assert "is not of type 'string'\n" in err("ECF_MICRO", 1)
    assert "should be non-empty" in err("ECF_MICRO", "")
    assert "is too long" in err("ECF_MICRO", "ab")
    assert not err("ECF_MICRO", "%")
    # ECF_DATE must be an 8-digit string:
    assert "is not of type 'string'\n" in err("ECF_DATE", 20260101)
    assert "does not match" in err("ECF_DATE", "2026abc1")
    assert "does not match" in err("ECF_DATE", "2026010")
    assert "does not match" in err("ECF_DATE", "202601011")
    assert not err("ECF_DATE", "20260101")
    # ECF_TIME must match HH:MM pattern:
    assert "is not of type 'string'\n" in err("ECF_TIME", 1200)
    assert "does not match" in err("ECF_TIME", "1200")
    assert "does not match" in err("ECF_TIME", "12:00:00")
    assert not err("ECF_TIME", "12:00")


# enkf


def test_schema_enkf():
    config = {
        "background_files": {"files": {"a": "/some/path"}, "ensemble_size": 3},
        "execution": {"executable": "/some/ioda.exe"},
        "files_to_copy": {"file1": "src1", "file2": "src2"},
        "files_to_link": {"link1": "src3", "link2": "src4"},
        "files_to_hardlink": {"link3": "src4"},
        "namelist": {"base_file": "/path/to/nml.in"},
        "rundir": "/run",
    }
    errors = schema_validator("enkf", "properties", "enkf")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("background_files", "execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_enkf_background_files(enkf_prop):
    errors = enkf_prop("background_files")
    # Both properties are required
    assert "'files' is a required property" in errors({"ensemble_size": 2})
    assert "'ensemble_size' is a required property" in errors({"files": {"foo": "bar"}})
    # Correct
    assert not errors(
        {
            "ensemble_size": 80,
            "files": {"foo": "bar"},
        }
    )


# esg-grid


def test_schema_esg_grid():
    config = {
        "execution": {"executable": "esg_grid"},
        "namelist": {"base_file": "/path", "validate": True},
        "rundir": "/run",
    }
    errors = schema_validator("esg-grid", "properties", "esg_grid")
    # Basic correctness:
    assert not errors(config)
    # Some top-level keys are required:
    for key in ("execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # Additional MPI support is not allowed:
    assert "Additional properties are not allowed ('mpicmd' was unexpected)" in errors(
        {"execution": {"mpicmd": "srun"}}
    )


def test_schema_esg_grid_namelist(esg_grid_prop, esg_namelist):
    errors = esg_grid_prop("namelist")
    # Just base_file is ok:
    assert not errors(esg_namelist)
    # base_file must be a string:
    assert "not valid" in errors({**esg_namelist, "base_file": 42})
    # Just update_values is ok, if it is complete:
    assert not errors(with_del(esg_namelist, "base_file"))
    # If base_file is not supplied, any missing namelist key is an error:
    assert "not valid" in errors(
        with_del(with_del(esg_namelist, "update_values", "regional_grid_nml", "delx"), "base_file")
    )
    # A missing namelist key is ok if base_file is supplied:
    assert not errors(with_del(esg_namelist, "update_values", "regional_grid_nml", "delx"))
    # regional_grid_nml is required with update_values:
    assert "not valid" in errors(with_del(esg_namelist, "update_values", "regional_grid_nml"))
    # At least one of base_file and/or update_values is required:
    assert "not valid" in errors({})


@mark.parametrize("key", ["delx", "dely", "lx", "ly", "pazi", "plat", "plon"])
def test_schema_esg_grid_namelist_content(key):
    config: dict = {
        "regional_grid_nml": {
            "delx": 42,
            "dely": 42,
            "lx": 42,
            "ly": 42,
            "pazi": 42,
            "plat": 42,
            "plon": 42,
        }
    }
    errors = partial(schema_validator("esg-grid", "$defs", "namelist_content"))
    assert not errors(config)
    # A floating-point value is ok:
    config["regional_grid_nml"][key] = 3.14
    assert not errors(config)
    # It is an error for the value to be of type string:
    config["regional_grid_nml"][key] = "foo"
    assert "not of type 'number'" in errors(config)
    # Each key is required:
    assert "is a required property" in errors(with_del(config, "regional_grid_nml", key))


def test_schema_esg_grid_rundir(esg_grid_prop):
    errors = esg_grid_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# execution-parallel


def test_schema_execution_parallel():
    config = {"executable": "fv3"}
    batchargs = {"batchargs": {"queue": "string", "walltime": "string"}}
    mpiargs = {"mpiargs": ["--flag1", "--flag2"]}
    threads = {"threads": 32}
    errors = schema_validator("execution-parallel")
    # Basic correctness:
    assert not errors(config)
    # execution is required:
    assert "'executable' is a required property" in errors({})
    # batchargs may optionally be specified:
    assert not errors({**config, **batchargs})
    # mpiargs may be optionally specified:
    assert not errors({**config, **mpiargs})
    # threads may optionally be specified:
    assert not errors({**config, **threads})
    # All properties are ok:
    assert not errors({**config, **batchargs, **mpiargs, **threads})
    # Additional properties are not allowed:
    assert "Additional properties are not allowed" in errors(
        {**config, **mpiargs, **threads, "foo": "bar"}
    )


def test_schema_execution_parallel__executable():
    errors = schema_validator("execution-parallel", "properties", "executable")
    # String value is ok:
    assert not errors("fv3.exe")
    # Null value is ok:
    assert not errors(None)
    # Anything else is not:
    assert "42 is not of type 'null', 'string'\n" in errors(42)


def test_schema_execution_parallel__mpiargs():
    errors = schema_validator("execution-parallel", "properties", "mpiargs")
    # Basic correctness:
    assert not errors(["string1", "string2"])
    # mpiargs may be empty:
    assert not errors([])
    # String values are expected:
    assert "42 is not of type 'string'\n" in errors(["string1", 42])


def test_schema_execution_parallel__shell():
    errors = schema_validator("execution-parallel", "properties", "shell")
    # String value is ok:
    assert not errors("/bin/sh")
    # Null value is ok:
    assert not errors(None)
    # Anything else is not:
    assert "42 is not of type 'null', 'string'\n" in errors(42)


def test_schema_execution_parallel__threads():
    errors = schema_validator("execution-parallel", "properties", "threads")
    # threads must be non-negative, and an integer:
    assert not errors(1)
    assert not errors(4)
    assert "0 is less than the minimum of 1" in errors(0)
    assert "3.14 is not of type 'integer'\n" in errors(3.14)


# execution-serial


def test_schema_execution_serial():
    config = {"executable": "fv3"}
    batchargs = {"batchargs": {"queue": "string", "walltime": "string"}}
    errors = schema_validator("execution-serial")
    # Basic correctness:
    assert not errors(config)
    # execution is required:
    assert "'executable' is a required property" in errors({})
    # batchargs may optionally be specified:
    assert not errors({**config, **batchargs})
    # All properties are ok:
    assert not errors({**config, **batchargs})
    # Additional properties are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_execution_serial__executable():
    errors = schema_validator("execution-serial", "properties", "executable")
    # String value is ok:
    assert not errors("fv3.exe")
    # Null value is ok:
    assert not errors(None)
    # Anything else is not:
    assert "42 is not of type 'null', 'string'\n" in errors(42)


def test_schema_execution_serial__shell():
    errors = schema_validator("execution-serial", "properties", "shell")
    # String value is ok:
    assert not errors("/bin/sh")
    # Null value is ok:
    assert not errors(None)
    # Anything else is not:
    assert "42 is not of type 'null', 'string'\n" in errors(42)


# files-to-stage


def test_schema_stage_files():
    errors = schema_validator("files-to-stage")
    # The input must be an dict:
    assert "is not of type 'object'\n" in errors([])
    # A str -> str dict is ok:
    assert not errors({"file1": "/path/to/file1", "file2": "/path/to/file2"})
    # An empty dict is not allowed:
    assert non_empty_dict(errors({}))
    # Non-string values are not allowed:
    assert "True is not of type 'fs_src'\n" in errors({"file1": True})


# filter-topo


def test_schema_filter_topo():
    config = {
        "config": {
            "input_grid_file": "/path/to/grid/file",
            "filtered_orog": "/path/to/filtered/orog/file",
            "input_raw_orog": "/path/to/raw/orog/file",
        },
        "execution": {
            "executable": "/path/to/filter_topo",
        },
        "namelist": {
            "update_values": {
                "filter_topo_nml": {
                    "grid_file": "/path/to/grid/file",
                    "grid_type": 0,
                    "mask_field": "land_frac",
                    "regional": True,
                    "res": 403,
                    "stretch_fac": 0.999,
                    "topo_field": "orog_filt",
                    "topo_file": "/path/to/topo/file",
                    "zero_ocean": True,
                }
            }
        },
        "rundir": "/path/to/run/dir",
    }
    errors = schema_validator("filter-topo", "properties", "filter_topo")
    nmlkeys = ("namelist", "update_values", "filter_topo_nml")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are requried:
    for key in ["config", "execution", "namelist", "rundir"]:
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Other top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(config, "bar", "foo"))
    # Top-level rundir key requires a string value:
    assert "is not of type 'string'\n" in errors(with_set(config, None, "rundir"))
    # All config keys are requried:
    for key in ["filtered_orog", "input_grid_file", "input_raw_orog"]:
        assert f"'{key}' is a required property" in errors(with_del(config, "config", key))
    # Other config keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        with_set(config, "bar", "config", "foo")
    )
    # Some config keys require string values:
    for key in ["input_grid_file"]:
        assert "is not of type 'string'\n" in errors(with_set(config, None, "config", key))
    # Namelist filter_topo_nml is required:
    assert "is a required property" in errors(with_del(config, *nmlkeys))
    # Additional namelists are not allowed:
    assert "not allowed" in errors(
        with_set(config, {}, "namelist", "update_values", "additonal_namelist")
    )
    # All filter_topo_nml keys are optional:
    for key in [
        "grid_file",
        "grid_type",
        "mask_field",
        "regional",
        "res",
        "stretch_fac",
        "topo_field",
        "topo_file",
        "zero_ocean",
    ]:
        assert not errors(with_del(config, *nmlkeys, key))
    # Additional filter_topo_nml keys are allowd:
    assert not errors(with_set(config, "val", *nmlkeys, "key"))
    # Some filter_topo_nml keys require boolean values:
    for key in ["regional", "zero_ocean"]:
        assert "is not of type 'boolean'\n" in errors(with_set(config, None, *nmlkeys, key))
    # Some filter_topo_nml keys require integer values:
    for key in ["grid_type", "res"]:
        assert "is not of type 'integer'\n" in errors(with_set(config, None, *nmlkeys, key))
    # Some filter_topo_nml keys require number values:
    for key in ["stretch_fac"]:
        assert "is not of type 'number'\n" in errors(with_set(config, None, *nmlkeys, key))
    # Some filter_topo_nml keys require string values:
    for key in ["grid_file", "mask_field", "topo_field", "topo_file"]:
        assert "is not of type 'string'\n" in errors(with_set(config, None, *nmlkeys, key))


# fv3


def test_schema_fv3():
    config = {
        "diag_table": {"template_file": "/path"},
        "domain": "regional",
        "execution": {"executable": "fv3"},
        "field_table": {"base_file": "/path"},
        "lateral_boundary_conditions": {"interval_hours": 1, "offset": 0, "path": "/some/file"},
        "length": 3,
        "namelist": {"base_file": "/path", "validate": True},
        "rundir": "/run",
    }
    errors = schema_validator("fv3", "properties", "fv3")
    # Basic correctness:
    assert not errors(config)
    # Some top-level keys are required:
    for key in (
        "domain",
        "execution",
        "lateral_boundary_conditions",
        "length",
        "namelist",
        "rundir",
    ):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Some top-level keys are optional:
    assert not errors(
        {
            **config,
            "files_to_copy": {"fn": "/path"},
            "files_to_link": {"fn": "/path"},
            "model_configure": {"base_file": "/path"},
            "namelist": {"base_file": "/path", "validate": True},
        }
    )
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # lateral_boundary_conditions are optional when domain is global:
    assert not errors({**with_del(config, "lateral_boundary_conditions"), "domain": "global"})


def test_schema_fv3_diag_table(fv3_prop):
    errors = fv3_prop("diag_table")
    # String value is ok:
    assert not errors({"template_file": "/path/to/file", "template_values": {"foo": "bar"}})
    # Anything else is not:
    assert "42 is not of type 'object'\n" in errors(42)


def test_schema_fv3_domain(fv3_prop):
    errors = fv3_prop("domain")
    # There is a fixed set of domain values:
    assert "'foo' is not one of ['global', 'regional']" in errors("foo")


def test_schema_fv3_lateral_boundary_conditions(fv3_prop):
    config = {
        "interval_hours": 1,
        "offset": 0,
        "path": "/some/path",
    }
    errors = fv3_prop("lateral_boundary_conditions")
    # Basic correctness:
    assert not errors(config)
    # All lateral_boundary_conditions items are required:
    assert "'interval_hours' is a required property" in errors(with_del(config, "interval_hours"))
    assert "'offset' is a required property" in errors(with_del(config, "offset"))
    assert "'path' is a required property" in errors(with_del(config, "path"))
    # interval_hours must be an integer of at least 1:
    assert "0 is less than the minimum of 1" in errors(with_set(config, 0, "interval_hours"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "interval_hours"))
    # offset must be an integer of at least 0:
    assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, "offset"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "offset"))
    # path must be a string:
    assert "42 is not of type 'string'\n" in errors(with_set(config, 42, "path"))


def test_schema_fv3_length(fv3_prop):
    errors = fv3_prop("length")
    # Positive int is ok:
    assert not errors(6)
    # Zero is not ok:
    assert "0 is less than the minimum of 1" in errors(0)
    # A negative number is not ok:
    assert "-1 is less than the minimum of 1" in errors(-1)
    # Something other than an int is not ok:
    assert "'a string' is not of type 'integer'\n" in errors("a string")


def test_schema_fv3_model_configure(fv3_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"foo": 42}}
    errors = fv3_prop("model_configure")
    # Just base_file is ok:
    assert not errors(base_file)
    # But base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_fv3_model_configure_update_values(fv3_prop):
    errors = fv3_prop("model_configure", "properties", "update_values")
    # boolean, number, and string values are ok:
    assert not errors({"bool": True, "int": 42, "float": 3.14, "string": "foo"})
    # Other types are not, e.g.:
    assert "None is not of type 'boolean', 'number', 'string'\n" in errors({"null": None})
    # At least one entry is required:
    assert non_empty_dict(errors({}))


def test_schema_fv3_namelist(fv3_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"nml": {"var": "val"}}}
    errors = fv3_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_fv3_namelist_update_values(fv3_prop):
    errors = fv3_prop("namelist", "properties", "update_values")
    # array, boolean, number, and string values are ok:
    assert not errors(
        {"nml": {"array": [1, 2, 3], "bool": True, "int": 42, "float": 3.14, "string": "foo"}}
    )
    # Other types are not, e.g.:
    assert "None is not of type 'array', 'boolean', 'number', 'string'\n" in errors(
        {"nml": {"null": None}}
    )
    # At least one namelist entry is required:
    assert non_empty_dict(errors({}))
    # Allow empty namelists
    assert not errors({"nml": {}})


def test_schema_fv3_rundir(fv3_prop):
    errors = fv3_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# global-equiv-resol


def test_schema_global_equiv_resol():
    config = {
        "execution": {"executable": "/some/global_equiv_resol.exe"},
        "input_grid_file": "/some/input_grid_file",
        "rundir": "/run",
    }
    errors = schema_validator("global-equiv-resol", "properties", "global_equiv_resol")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("execution", "input_grid_file", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


@mark.parametrize("schema_entry", ["rundir", "input_grid_file"])
def test_schema_global_equiv_resol_paths(global_equiv_resol_prop, schema_entry):
    errors = global_equiv_resol_prop(schema_entry)
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# gsi


def test_schema_gsi():
    config = {
        "coupler.res": {"template_file": "/some/path/to/file"},
        "execution": {"executable": "/some/ioda.exe"},
        "files_to_copy": {"file1": "src1", "file2": "src2"},
        "files_to_link": {"link1": "src3", "link2": "src4"},
        "files_to_hardlink": {"link3": "src4"},
        "namelist": {"base_file": "/path/to/nml.in"},
        "obs_input_file": "/path/to/obs.txt",
        "rundir": "/run",
    }
    errors = schema_validator("gsi", "properties", "gsi")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("coupler.res", "execution", "namelist", "obs_input_file", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_gsi_coupler_res(gsi_prop):
    errors = gsi_prop("coupler.res")
    # At least template_file is required:
    assert "'template_file' is a required property" in errors({})
    # Just template_file is ok:
    assert not errors({"template_file": "/path/to/t.txt"})
    # Both template_file and template_values are ok:
    assert not errors(
        {
            "template_file": "/path/to/t.txt",
            "template_values": {"dt": 100},
        }
    )


def test_schema_gsi_filelist(gsi_prop):
    errors = gsi_prop("filelist")
    # Make sure it's a list of strings:
    assert not errors(["a", "b"])
    assert "is not of type 'array'" in errors({"a": "foo", "b": "bar"})
    assert "is not of type 'string'" in errors([1, 2])
    # Make sure it has entries (different versions of jsonschema emit different error messages for
    # the same issue):
    assert any(x in errors([]) for x in ["should be non-empty", "is too short"])


def test_schema_gsi_namelist(gsi_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"nml": {"var": "val"}}}
    errors = gsi_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_gsi_namelist_update_values(gsi_prop):
    errors = gsi_prop("namelist", "properties", "update_values")
    # array, boolean, number, and string values are ok:
    assert not errors(
        {"nml": {"array": [1, 2, 3], "bool": True, "int": 42, "float": 3.14, "string": "foo"}}
    )
    # Other types are not, e.g.:
    assert "None is not of type 'array', 'boolean', 'number', 'string'\n" in errors(
        {"nml": {"null": None}}
    )
    # At least one namelist entry is required:
    assert non_empty_dict(errors({}))
    # Allow for empty namelist entries:
    assert not errors({"nml": {}})


def test_schema_gsi_rundir(gsi_prop):
    errors = gsi_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# ioda


def test_schema_ioda():
    config = {
        "configuration_file": {
            "base_file": "/path/to/ioda.yaml",
            "update_values": {"foo": "bar", "baz": "qux"},
        },
        "execution": {"executable": "/some/ioda.exe"},
        "files_to_copy": {"file1": "src1", "file2": "src2"},
        "files_to_link": {"link1": "src3", "link2": "src4"},
        "rundir": "/run",
    }
    errors = schema_validator("ioda", "properties", "ioda")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("configuration_file", "execution", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_ioda_configuration_file(ioda_prop):
    bf = {"base_file": "/path/to/ioda.yaml"}
    uv = {"update_values": {"foo": "bar", "baz": "qux"}}
    errors = ioda_prop("configuration_file")
    # base_file and update_values are ok together:
    assert not errors({**bf, **uv})
    # And either is ok alone:
    assert not errors(bf)
    assert not errors(uv)
    # update_values cannot be empty:
    assert non_empty_dict(errors({"update_values": {}}))


def test_schema_ioda_rundir(ioda_prop):
    errors = ioda_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# iso8601


@mark.parametrize(
    "value",
    [
        "2026-11-19",
        "2026-11-19 00:00:00",
        "2026-11-19T00:00:00",
        date(2026, 11, 19),
        datetime(2026, 11, 19, tzinfo=UTC).replace(tzinfo=None),
    ],
)
def test_schema_iso8601(value, utc):
    assert not schema_validator("iso8601")(value)
    parsed = to_datetime(value)
    assert isinstance(parsed, datetime)
    assert parsed == utc(2026, 11, 19)


@mark.parametrize(
    "value", ["2026-11", "2026-11-19T", "2026-11-19T00:00", "2026-11-19T00:00:00Z", 42]
)
def test_schema_iso8601_invalid(value):
    assert schema_validator("iso8601")(value)


# jedi


def test_schema_jedi():
    config = {
        "configuration_file": {
            "base_file": "/path/to/jedi.yaml",
            "update_values": {"foo": "bar", "baz": "qux"},
        },
        "execution": {"executable": "/some/jedi.exe"},
        "files_to_copy": {"file1": "src1", "file2": "src2"},
        "files_to_link": {"link1": "src3", "link2": "src4"},
        "rundir": "/run",
    }
    errors = schema_validator("jedi", "properties", "jedi")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("configuration_file", "execution", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_jedi_configuration_file(jedi_prop):
    bf = {"base_file": "/path/to/jedi.yaml"}
    uv = {"update_values": {"foo": "bar", "baz": "qux"}}
    errors = jedi_prop("configuration_file")
    # base_file and update_values are ok together:
    assert not errors({**bf, **uv})
    # And either is ok alone:
    assert not errors(bf)
    assert not errors(uv)
    # update_values cannot be empty:
    assert non_empty_dict(errors({"update_values": {}}))


def test_schema_jedi_rundir(jedi_prop):
    errors = jedi_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# make-hgrid


def test_schema_make_hgrid():
    config = {
        "config": {"grid_type": "from_file", "my_grid_file": "/path/to/my_grid_file"},
        "execution": {"executable": "make_hgrid"},
        "rundir": "/run",
    }
    errors = schema_validator("make-hgrid", "properties", "make_hgrid")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("config", "execution", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_make_hgrid_grid_type():
    # Get errors function from schema_validator
    errors = schema_validator("make-hgrid", "properties", "make_hgrid", "properties", "config")

    # config needs at least the grid_type key:
    assert "'grid_type' is a required property" in errors({})

    # If grid_type is "from_file", my_grid_file is required
    assert "'my_grid_file' is a required property" in errors({"grid_type": "from_file"})

    # If grid_type is "tripolar_grid" or "regular_lonlat_grid",
    # nxbnds, nybnds, xbnds, and ybnds are required.
    for prop in ("nxbnds", "nybnds", "xbnds", "ybnds"):
        for grid_type in ("tripolar_grid", "regular_lonlat_grid"):
            assert f"'{prop}' is a required property" in errors({"grid_type": grid_type})

    # If grid_type is "simple_cartesian_grid",
    # nxbnds, nybnds, xbnds, ybnds, simple_dx, and simple_dy are required
    for prop in ("nxbnds", "nybnds", "xbnds", "ybnds", "simple_dx", "simple_dy"):
        assert f"'{prop}' is a required property" in errors({"grid_type": "simple_cartesian_grid"})

    # If grid_type is "f_plane_grid" or "beta_plane_grid", f_plane_latitude is required.
    for grid_type in ("f_plane_grid", "beta_plane_grid"):
        assert "'f_plane_latitude' is a required property" in errors({"grid_type": grid_type})

    # If grid_type is "gnomonic_ed" and nest_grids is present, halo is required
    assert "'halo' is a required property" in errors({"grid_type": "gnomonic_ed", "nest_grids": 1})

    # If do_schmidt and do_cube_transform are present,
    # stretch_factor, target_lat, and target_lon are required
    for prop in ("stretch_factor", "target_lat", "target_lon"):
        assert f"'{prop}' is a required property" in errors(
            {"do_schmidt": True, "do_cube_transform": True}
        )


def test_schema_make_hgrid_rundir(make_hgrid_prop):
    errors = make_hgrid_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# make-solo-mosaic


def test_schema_make_solo_mosaic():
    config = {
        "config": {"dir": "path/to/dir", "num_tiles": 1},
        "execution": {"executable": "make_solo_mosaic"},
        "rundir": "/run",
    }
    errors = schema_validator("make-solo-mosaic", "properties", "make_solo_mosaic")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("config", "execution", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_make_solo_mosaic_config(make_solo_mosaic_prop):
    errors = make_solo_mosaic_prop("config")
    for key in ("dir", "num_tiles"):
        # All config keys are required:
        assert f"'{key}' is a required property" in errors({})
        # A string value is ok for dir:
        if key == "dir":
            assert "not of type 'string'" in str(errors({key: 42}))
        # num_tiles must be an integer:
        else:
            assert "not of type 'integer'" in str(errors({key: "/path/"}))
        # It is an error for the value to be a floating-point value:
        assert "not of type" in str(errors({key: 3.14}))
        # It is an error not to supply a value:
        assert "None is not of type" in str(errors({key: None}))


def test_schema_make_solo_mosaic_rundir(make_solo_mosaic_prop):
    errors = make_solo_mosaic_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# makedirs


def test_schema_makedirs():
    errors = schema_validator("makedirs")
    # The input must be an dict:
    assert "is not of type 'object'\n" in errors([])
    # Basic correctness:
    assert not errors({"makedirs": ["/path/to/dir1", "/path/to/dir2"]})
    # An empty array is not allowed:
    assert non_empty_list(errors({"makedirs": []}))
    # Non-string values are not allowed:
    assert "True is not of type 'string'\n" in errors({"makedirs": [True]})


# mpas


def test_schema_mpas(mpas_streams):
    config = {
        "domain": "regional",
        "execution": {"executable": "atmosphere_model"},
        "lateral_boundary_conditions": {"interval_hours": 3, "offset": 3, "path": "/path/to/lbcs"},
        "length": 6,
        "namelist": {"base_file": "path/to/simple.nml", "validate": True},
        "rundir": "path/to/rundir",
        "streams": mpas_streams,
    }
    errors = schema_validator("mpas", "properties", "mpas")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("domain", "execution", "length", "namelist", "rundir", "streams"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # lateral_boundary_conditions are optional when domain is global:
    assert not errors({**with_del(config, "lateral_boundary_conditions"), "domain": "global"})


def test_schema_mpas_domain(mpas_prop):
    errors = mpas_prop("domain")
    # There is a fixed set of domain values:
    assert "'foo' is not one of ['global', 'regional']" in errors("foo")


def test_schema_mpas_lateral_boundary_conditions(mpas_prop):
    config = {
        "interval_hours": 1,
        "offset": 0,
        "path": "/some/path",
    }
    errors = mpas_prop("lateral_boundary_conditions")
    # Basic correctness:
    assert not errors(config)
    # All lateral_boundary_conditions items are required:
    assert "'interval_hours' is a required property" in errors(with_del(config, "interval_hours"))
    assert "'offset' is a required property" in errors(with_del(config, "offset"))
    assert "'path' is a required property" in errors(with_del(config, "path"))
    # interval_hours must be an integer of at least 1:
    assert "0 is less than the minimum of 1" in errors(with_set(config, 0, "interval_hours"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "interval_hours"))
    # offset must be an integer of at least 0:
    assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, "offset"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "offset"))
    # path must be a string:
    assert "42 is not of type 'string'\n" in errors(with_set(config, 42, "path"))


def test_schema_mpas_length(mpas_prop):
    errors = mpas_prop("length")
    # Positive int is ok:
    assert not errors(6)
    # Zero is not ok:
    assert "0 is less than or equal to the minimum of 0" in errors(0)
    # A negative number is not ok:
    assert "-1 is less than or equal to the minimum of 0" in errors(-1)
    # Something other than an int is not ok:
    assert "'a string' is not of type 'number'\n" in errors("a string")


def test_schema_mpas_namelist(mpas_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"nml": {"var": "val"}}}
    errors = mpas_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_mpas_namelist_update_values(mpas_prop):
    errors = mpas_prop("namelist", "properties", "update_values")
    # array, boolean, number, and string values are ok:
    assert not errors(
        {"nml": {"array": [1, 2, 3], "bool": True, "int": 42, "float": 3.14, "string": "foo"}}
    )
    # Other types are not, e.g.:
    assert "None is not of type 'array', 'boolean', 'number', 'string'\n" in errors(
        {"nml": {"null": None}}
    )
    # At least one namelist entry is required:
    assert non_empty_dict(errors({}))
    # Allow empty namelists
    assert not errors({"nml": {}})


def test_schema_mpas_rundir(mpas_prop):
    errors = mpas_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# mpas-init


def test_schema_mpas_init(mpas_streams):
    config = {
        "boundary_conditions": {
            "interval_hours": 6,
            "length": 12,
            "offset": 0,
            "path": "/path/to/bcs",
        },
        "execution": {"executable": "mpas_init"},
        "namelist": {"base_file": "path/to/simple.nml", "validate": True},
        "rundir": "path/to/rundir",
        "streams": mpas_streams,
    }
    errors = schema_validator("mpas-init", "properties", "mpas_init")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("execution", "namelist", "rundir", "streams"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_mpas_init_boundary_conditions(mpas_init_prop):
    config = {
        "interval_hours": 1,
        "length": 1,
        "offset": 0,
        "path": "/some/path",
    }
    errors = mpas_init_prop("boundary_conditions")
    # Basic correctness:
    assert not errors(config)
    # All lateral_boundary_conditions items are required:
    assert "'interval_hours' is a required property" in errors(with_del(config, "interval_hours"))
    assert "'length' is a required property" in errors(with_del(config, "length"))
    assert "'offset' is a required property" in errors(with_del(config, "offset"))
    assert "'path' is a required property" in errors(with_del(config, "path"))
    # interval_hours must be an integer of at least 1:
    assert "0 is less than the minimum of 1" in errors(with_set(config, 0, "interval_hours"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "interval_hours"))
    # offset must be an integer of at least 0:
    assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, "offset"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "offset"))
    # path must be a string:
    assert "42 is not of type 'string'\n" in errors(with_set(config, 42, "path"))
    # length must be a positive int
    assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, "length"))
    assert "'s' is not of type 'integer'\n" in errors(with_set(config, "s", "length"))


def test_schema_mpas_init_namelist(mpas_init_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"nml": {"var": "val"}}}
    errors = mpas_init_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_mpas_init_namelist_update_values(mpas_init_prop):
    errors = mpas_init_prop("namelist", "properties", "update_values")
    # array, boolean, number, and string values are ok:
    assert not errors(
        {"nml": {"array": [1, 2, 3], "bool": True, "int": 42, "float": 3.14, "string": "foo"}}
    )
    # Other types are not, e.g.:
    assert "None is not of type 'array', 'boolean', 'number', 'string'\n" in errors(
        {"nml": {"null": None}}
    )
    # At least one namelist entry is required:
    assert non_empty_dict(errors({}))
    # Allow empty namelists
    assert not errors({"nml": {}})


def test_schema_mpas_init_rundir(mpas_init_prop):
    errors = mpas_init_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# mpas-streams


def test_schema_mpas_streams(mpas_streams):
    errors = schema_validator("mpas-streams")
    # Basic correctness:
    assert not errors(mpas_streams)


@mark.parametrize("val", ["foo", "1-2-3"])
def test_schema_mpas_streams_properties_filename_interval_fail_always(mpas_streams, val):
    errors = schema_validator("mpas-streams")
    assert "is not valid" in errors(
        with_set(mpas_streams, val, "stream-inout", "filename_interval")
    )


@mark.parametrize(("bad", "good"), [("in", "out"), ("out", "in")])
def test_schema_mpas_streams_properties_filename_interval_fail_io(bad, good, mpas_streams):
    errors = schema_validator("mpas-streams")
    assert f"'{good}put_interval' is a required property" in errors(
        with_del(mpas_streams, f"stream-{good}", f"{good}put_interval")
    )
    assert "is not valid" in errors(
        with_set(mpas_streams, f"{bad}put_interval", f"stream-{good}", "filename_interval")
    )


@mark.parametrize(
    "val",
    [
        "input_interval",
        "none",
        "output_interval",
        "1111-22-33_44:55:66",
        "111-2-3_4:5:6",
        "11-2-3_4:5:6",
        "1-2-3_4:5:6",
        "2-3_4:5:6",
        "3_4:5:6",
        "4:5:6",
        "5:6",
        "6",
    ],
)
def test_schema_mpas_streams_properties_filename_interval_pass(mpas_streams, val):
    errors = schema_validator("mpas-streams")
    assert not errors(with_set(mpas_streams, val, "stream-inout", "filename_interval"))


def test_schema_mpas_streams_properties_reference_time(mpas_streams):
    errors = schema_validator("mpas-streams")
    assert not errors(
        with_set(mpas_streams, "2025-05-16_12:00:00", "stream-inout", "reference_time")
    )
    assert "does not match" in errors(
        with_set(mpas_streams, "2025-05-16T12:00:00", "stream-inout", "reference_time")
    )


def test_schema_mpas_streams_intervals(mpas_streams):
    # Interval items are conditionally required based on input/output settings.
    errors = schema_validator("mpas-streams")
    assert "'input_interval' is a required property" in errors(
        with_del(mpas_streams, "stream-in", "input_interval")
    )
    assert "'output_interval' is a required property" in errors(
        with_del(mpas_streams, "stream-out", "output_interval")
    )
    x = {"x": {"filename_template": "t", "mutable": False, "type": "input;output"}}
    assert "'input_interval' is a required property" in errors(
        {**x, "output_interval": "initial_only"}
    )
    assert "'output_interval' is a required property" in errors(
        {**x, "input_interval": "initial_only"}
    )


def test_schema_mpas_streams_properties_optional(mpas_streams):
    props = {
        "clobber_mode",
        "filename_interval",
        "files",
        "io_type",
        "packages",
        "precision",
        "reference_time",
        "streams",
        "var_arrays",
        "var_structs",
        "vars",
    }
    exercised = set()
    errors = schema_validator("mpas-streams")
    for k, v in mpas_streams.items():
        for prop in props:
            if prop in v:
                assert not errors(with_del(mpas_streams, k, prop))
                exercised.add(prop)
    assert exercised == props


def test_schema_mpas_streams_properties_required(mpas_streams):
    props = {"filename_template", "mutable", "type"}
    exercised = set()
    errors = schema_validator("mpas-streams")
    for k in mpas_streams:
        for prop in props:
            assert "is a required property" in errors(with_del(mpas_streams, k, prop))
            exercised.add(prop)
    assert exercised == props


def test_schema_mpas_streams_properties_values_array(mpas_streams):
    errors = schema_validator("mpas-streams")
    for k, v in mpas_streams.items():
        for prop in ["files", "streams", "vars", "var_arrays", "var_structs"]:
            assert "is not of type 'array'\n" in errors({k: {**v, prop: None}})
            assert "is not of type 'string'\n" in errors({k: {**v, prop: [None]}})
            assert non_empty_list(errors({k: {**v, prop: []}}))


def test_schema_mpas_streams_properties_boolean(mpas_streams):
    errors = schema_validator("mpas-streams")
    for k, v in mpas_streams.items():
        for prop in ["mutable"]:
            assert "is not of type 'boolean'\n" in errors({k: {**v, prop: None}})


def test_schema_mpas_streams_properties_enum(mpas_streams):
    errors = schema_validator("mpas-streams")
    for k, v in mpas_streams.items():
        assert (
            "is not one of ['overwrite', 'truncate', 'replace_files', 'never_modify', 'append']"
            in errors({k: {**v, "clobber_mode": None}})
        )
        assert "is not one of ['pnetcdf', 'pnetcdf,cdf5', 'netcdf', 'netcdf4']" in errors(
            {k: {**v, "io_type": None}}
        )
        assert "is not one of ['single', 'double', 'native']" in errors(
            {k: {**v, "precision": None}}
        )
        assert "is not one of ['input', 'input;output', 'none', 'output'" in errors(
            {k: {**v, "type": None}}
        )


def test_schema_mpas_streams_properties_string(mpas_streams):
    errors = schema_validator("mpas-streams")
    for k, v in mpas_streams.items():
        for prop in [
            "filename_template",
            "input_interval",
            "output_interval",
            "packages",
            "reference_time",
        ]:
            assert "is not of type 'string'\n" in errors({k: {**v, prop: None}})


# mpassit


def test_schema_mpassit():
    config = {
        "execution": {"executable": "mpassit"},
        "files_to_copy": {"a.txt": "/path/to/a.txt"},
        "files_to_link": {"a.txt": "/path/to/a.txt"},
        "namelist": {"base_file": "/path/to/simple.nml", "validate": True},
        "rundir": "/path/to/rundir",
    }
    errors = schema_validator("mpassit", "properties", "mpassit")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys that are required
    for key in ("execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_mpassit_namelist(mpassit_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"config": {"esmf_log": True}}}
    errors = mpassit_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_mpassit_namelist_update_values(mpassit_config, mpassit_prop):
    config = mpassit_config["namelist"]["update_values"]["config"]
    errors = mpassit_prop("namelist", "properties", "update_values", "properties", "config")
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # Namelist values must be of the correct type:
    # boolean
    for key in [
        "esmf_log",
        "interp_diag",
        "interp_hist",
        "is_regional",
        "wrf_mod_vars",
    ]:
        assert "not of type 'boolean'" in errors(with_set(config, None, key))
    # integer
    for key in [
        "i_target",
        "j_target",
        "nx",
        "ny",
    ]:
        assert "not of type 'integer'" in errors(with_set(config, None, key))
    # number
    for key in [
        "dx",
        "dy",
        "missing_value",
        "pole_lat",
        "pole_lon",
        "ref_lat",
        "ref_lon",
        "ref_x",
        "ref_y",
        "stand_lon",
        "truelat1",
        "truelat2",
    ]:
        assert "not of type 'number'" in errors(with_set(config, None, key))
    # string
    for key in [
        "block_decomp_file",
        "diag_file_input_grid",
        "file_target_grid",
        "grid_file_input_grid",
        "hist_file_input_grid",
        "output_file",
        "target_grid_type",
    ]:
        assert "not of type 'string'" in errors(with_set(config, None, key))
    # enum
    assert "is not one of" in errors(with_set(config, None, "target_grid_type"))


# namelist


def test_schema_namelist():
    errors = schema_validator("namelist")
    # Basic correctness (see also namelist_names_values test):
    assert not errors(
        {
            "namelist": {
                "array": [1, 2, 3],
                "boolean": True,
                "float": 3.14,
                "integer": 42,
                "string": "foo",
            }
        }
    )
    # Other types at the name-value level are not allowed:
    errormsg = "%s is not of type 'array', 'boolean', 'number', 'string'\n"
    assert errormsg % "None" in errors({"namelist": {"nonetype": None}})
    assert errormsg % "{}" in errors({"namelist": {"dict": {}}})
    # Needs at least one namelist value:
    assert non_empty_dict(errors({}))
    # Allow empty namelists
    assert not errors({"namelist": {}})
    # Namelist level must be a mapping:
    assert "[] is not of type 'object'\n" in errors([])
    # Name-value level level must be a mapping:
    assert "[] is not of type 'object'\n" in errors({"namelist": []})


# orog


def test_schema_orog():
    config: dict = {
        "execution": {
            "executable": "/path/to/orog",
        },
        "grid_file": "/path/to/grid/file",
        "mask": False,
        "merge": "none",
        "old_line1_items": {
            "blat": 0,
            "efac": 0,
            "jcap": 0,
            "latb": 0,
            "lonb": 0,
            "mtnres": 1,
            "nr": 0,
            "nf1": 0,
            "nf2": 0,
        },
        "orog_file": "/path/to/orog/file",
        "rundir": "/path/to/run/dir",
    }

    errors = schema_validator("orog", "properties", "orog")
    # Basic correctness:
    assert not errors(config)
    # All 9 config keys are required:
    assert "does not have enough properties" in errors(with_del(config, "old_line1_items", "blat"))
    # Other config keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        with_set(config, "bar", "old_line1_items", "foo")
    )
    # All old_line1_items keys require integer values:
    for key in config["old_line1_items"]:
        assert "is not of type 'integer'\n" in errors(
            with_set(config, None, "old_line1_items", key)
        )
    # Some top level keys are required:
    for key in ["execution", "grid_file", "rundir"]:
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Other top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(config, "bar", "foo"))
    # The mask key requires boolean values:
    assert "is not of type 'boolean'\n" in errors({"mask": None})
    # Top-level keys require a string value:
    for key in ["grid_file", "rundir", "merge", "orog_file"]:
        assert "is not of type 'string'\n" in errors(with_set(config, None, key))


# orog-gsl


def test_schema_orog_gsl():
    config = {
        "config": {
            "halo": 4,
            "input_grid_file": "/path/to/gridfile",
            "resolution": 304,
            "tile": 7,
            "topo_data_2p5m": "/path/to/topo2p5m",
            "topo_data_30s": "/path/to/topo30s",
        },
        "execution": {
            "executable": "/path/to/orog_gsl",
        },
        "rundir": "/path/to/run/dir",
    }
    errors = schema_validator("orog-gsl", "properties", "orog_gsl")
    # Basic correctness:
    assert not errors(config)
    # All config keys are requried:
    for key in ["halo", "input_grid_file", "resolution", "tile", "topo_data_2p5m", "topo_data_30s"]:
        assert f"'{key}' is a required property" in errors(with_del(config, "config", key))
    # Other config keys are not allowed:
    assert "Additional properties are not allowed" in errors(
        with_set(config, "bar", "config", "foo")
    )
    # Some config keys require integer values:
    for key in ["halo", "resolution", "tile"]:
        assert "is not of type 'integer'\n" in errors(with_set(config, None, "config", key))
    # Some config keys require string values:
    for key in ["input_grid_file", "topo_data_2p5m", "topo_data_30s"]:
        assert "is not of type 'string'\n" in errors(with_set(config, None, "config", key))
    # Some top level keys are required:
    for key in ["config", "execution", "rundir"]:
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Other top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(config, "bar", "foo"))
    # Top-level rundir key requires a string value:
    assert "is not of type 'string'\n" in errors(with_set(config, None, "rundir"))


# platform


def test_schema_platform():
    config = {"account": "me", "scheduler": "slurm"}
    errors = schema_validator("platform", "properties", "platform")
    # Basic correctness:
    assert not errors(config)
    # Extra top-level keys are forbidden:
    assert "Additional properties are not allowed" in errors(with_set(config, "bar", "foo"))
    # There is a fixed set of supported schedulers:
    assert "'foo' is not one of ['lsf', 'pbs', 'slurm']" in errors(
        with_set(config, "foo", "scheduler")
    )
    # account and scheduler are optional:
    assert not errors({})
    # account is required if scheduler is specified:
    assert "'account' is a dependency of 'scheduler'" in errors(with_del(config, "account"))
    # scheduler is required if account is specified:
    assert "'scheduler' is a dependency of 'account'" in errors(with_del(config, "scheduler"))


# rocoto


def test_schema_rocoto_compoundTimeString():
    errors = schema_validator("rocoto", "$defs", "compoundTimeString")
    # Just a string is ok:
    assert not errors("foo")
    # An int value is ok:
    assert not errors(20240103120000)
    # A simple cycle string is ok:
    assert not errors({"cyclestr": {"value": "@Y@m@d@H"}})
    # The "value" entry is required:
    assert "is not valid" in errors({"cyclestr": {}})
    # Unknown properties are not allowed:
    assert "is not valid" in errors({"cyclestr": {"foo": "bar"}})
    # An "offset" attribute may be provided:
    assert not errors({"cyclestr": {"value": "@Y@m@d@H", "attrs": {"offset": "06:00:00"}}})
    # The "offset" value must be a valid time string:
    assert "is not valid" in errors({"cyclestr": {"value": "@Y@m@d@H", "attrs": {"offset": "x"}}})


@mark.parametrize("key", ["bool", "bool_foo"])
def test_schema_rocoto_dependency_bool(key):
    errors = schema_validator("rocoto", "$defs", "dependency")
    # Boolean values are ok:
    assert not errors({key: True})
    assert not errors({key: False})
    # Non-boolean values are not:
    assert "'true' is not of type 'boolean'" in errors({key: "true"})
    assert "None is not of type 'boolean'" in errors({key: None})


def test_schema_rocoto_dependency_cycleexistdep():
    errors = schema_validator("rocoto", "$defs", "dependency")
    # Basic spec:
    assert not errors({"cycleexistdep": {"attrs": {"cycle_offset": "-06:00:00"}}})
    # A _<name> suffix is allowed:
    assert not errors({"cycleexistdep_foo": {"attrs": {"cycle_offset": 3600}}})
    # The "attrs" property is mandatory:
    assert "'attrs' is a required property" in errors({"cycleexistdep": {}})
    # The "cycle_offset" attribute is mandatory:
    assert "'cycle_offset' is a required property" in errors({"cycleexistdep": {"attrs": {}}})
    # The "cycle_offset" attribute must be a valid time:
    assert "is not valid" in errors({"cycleexistdep": {"attrs": {"cycle_offset": "foo"}}})
    # Other attributes are not allowed:
    assert "'foo' was unexpected" in errors(
        {"cycleexistdep": {"attrs": {"cycle_offset": 0, "foo": "bar"}}}
    )


def test_schema_rocoto_dependency_rb():
    errors = schema_validator("rocoto", "$defs", "dependency")
    # Basic spec:
    assert not errors({"rb": {"command": "true"}})
    # The "command" property is mandatory:
    assert "command' is a required property" in errors({"rb": {}})
    # A _<name> suffix is allowed:
    assert not errors({"rb_foo": {"command": "true"}})
    # Attributes are not allowed:
    assert "Additional properties are not allowed ('attrs' was unexpected)" in errors(
        {"rb": {"attrs": {"shell": "/bin/bash"}, "command": "true"}}
    )
    # The command is a compoundTimeString:
    assert not errors({"rb": {"command": {"cyclestr": {"value": "@Y > 2000"}}}})


def test_schema_rocoto_dependency_some():
    errors = schema_validator("rocoto", "$defs", "dependency")
    config = {"attrs": {"threshold": 0.5}, "taskdep": {"attrs": {"task": "foo"}}}
    # Basic spec:
    assert not errors({"some": config})
    # A _<name> suffix is allowed:
    assert not errors({"some_foo": config})
    # Nested dependencies are ok:
    assert not errors({"some": {**config, "and": {"bool": True}}})
    # The "attrs" property is mandatory:
    assert "'attrs' is a required property" in errors({"some": with_del(config, "attrs")})
    # The "threshold" attribute is mandatory:
    assert "'threshold' is a required property" in errors({"some": with_set(config, {}, "attrs")})
    # The "threshold" attribute must be in [0, 1]:
    assert not errors({"some": with_set(config, 0, "attrs", "threshold")})
    assert not errors({"some": with_set(config, 1, "attrs", "threshold")})
    assert "is greater than the maximum" in errors(
        {"some": with_set(config, 2, "attrs", "threshold")}
    )
    assert "is less than the minimum" in errors(
        {"some": with_set(config, -1, "attrs", "threshold")}
    )
    # At least one dependency is required:
    assert "does not have enough properties" in errors({"some": {"attrs": {"threshold": 0.5}}})
    # Unknown dependencies are not allowed:
    assert "'foo' was unexpected" in errors({"some": with_set(config, {}, "foo")})


def test_schema_rocoto_dependency_taskvalid():
    errors = schema_validator("rocoto", "$defs", "dependency")
    # Basic spec:
    assert not errors({"taskvalid": {"attrs": {"task": "foo"}}})
    # The "attrs" property is mandatory:
    assert "'attrs' is a required property" in errors({"taskvalid": {}})
    # The "task" attribute is mandatory:
    assert "'task' is a required property" in errors({"taskvalid": {"attrs": {}}})


def test_schema_rocoto_dependency_unknown():
    errors = schema_validator("rocoto", "$defs", "dependency")
    assert "'foo' was unexpected" in errors({"foo": {}})
    assert "should be non-empty" in errors({})


def test_schema_rocoto_dependency_sh():
    errors = schema_validator("rocoto", "$defs", "dependency")
    # Basic spec:
    assert not errors({"sh": {"command": "foo"}})
    # The "command" property is mandatory:
    assert "command' is a required property" in errors({"sh": {}})
    # A _<name> suffix is allowed:
    assert not errors({"sh_foo": {"command": "foo"}})
    # Optional attributes "runopt" and "shell" are supported:
    assert not errors(
        {"sh_foo": {"attrs": {"runopt": "-c", "shell": "/bin/bash"}, "command": "foo"}}
    )
    # Other attributes are not allowed:
    assert "Additional properties are not allowed ('color' was unexpected)" in errors(
        {"sh_foo": {"attrs": {"color": "blue"}, "command": "foo"}}
    )
    # The command is a compoundTimeString:
    assert not errors({"sh": {"command": {"cyclestr": {"value": "foo-@Y@m@d@H"}}}})


def test_schema_rocoto_metatask_children():
    errors = schema_validator("rocoto", "$defs", "metatask")
    task = {"command": "/bin/true", "cores": 1, "walltime": "00:01:00"}
    config = {"attrs": {"mode": "serial"}, "var": {"x": "1 2"}}
    # Any number of tasks and metatasks is ok:
    assert not errors({**config, **{f"task_{n}": task for n in range(5)}})
    assert not errors(
        {
            **config,
            "metatask_a": {"var": {"y": "3"}, "task_a": task},
            "task_b": task,
            "task_c": task,
        }
    )
    # At least one task or metatask is required:
    for invalid in [{"var": {"x": "1 2"}}, config]:
        assert "should not be valid under" in errors(invalid)


def test_schema_rocoto_metatask_attrs():
    errors = schema_validator("rocoto", "$defs", "metatask", "properties", "attrs")
    # Valid modes are "parallel" and "serial":
    assert not errors({"mode": "parallel"})
    assert not errors({"mode": "serial"})
    assert "'foo' is not one of ['parallel', 'serial']" in errors({"mode": "foo"})
    # Positive int is ok for throttle:
    assert not errors({"throttle": 42})
    assert not errors({"throttle": 0})
    assert "-1 is less than the minimum of 0" in errors({"throttle": -1})
    assert "'foo' is not of type 'integer'\n" in errors({"throttle": "foo"})


@mark.parametrize(
    ("keys", "ok"),
    [
        ([], False),
        (["rocoto"], True),
        (["rocoto", "workflow"], False),
        (["workflow"], True),  # NB: Remove when support for deprecated 'workflow' key is removed.
    ],
)
def test_schema_rocoto_root(keys, ok):
    errors = schema_validator("rocoto")
    block = {
        "attrs": {"realtime": False, "scheduler": "slurm"},
        "cycledef": [{"spec": "202311291200 202312011200 06:00:00"}],
        "log": {"value": "/path/to/log"},
        "tasks": {"task_foo": {"command": "/bin/true", "cores": 1, "walltime": "00:01:00"}},
    }
    assert (not errors(dict.fromkeys(keys, block))) is ok


def test_schema_rocoto_task_dependency():
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "tasks")
    config = {
        "task_foo": {
            "command": "/bin/true",
            "dependency": {
                "sh_true": {
                    "command": "/bin/true",
                },
            },
            "cores": 1,
            "walltime": "00:01:00",
        }
    }
    assert not errors(config)


def test_schema_rocoto_task_hangdependency():
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "tasks")
    config = {
        "task_foo": {
            "command": "/bin/true",
            "hangdependency": {
                "sh_false": {
                    "command": "/bin/false",
                },
            },
            "cores": 1,
            "walltime": "00:01:00",
        }
    }
    assert not errors(config)


def test_schema_rocoto_workflow_top():
    errors = schema_validator("rocoto", "$defs", "rocoto")
    config = {
        "attrs": {"realtime": False, "scheduler": "slurm"},
        "cycledef": [{"spec": "202311291200 202312011200 06:00:00"}],
        "log": {"value": "/path/to/log"},
        "tasks": {
            "task_foo": {
                "account": "a",
                "attrs": {"cycledefs": "default"},
                "command": "/bin/true",
                "nodes": "1:ppn=1",
                "walltime": "01:00:00",
            }
        },
    }
    # Basic correctness:
    assert not errors(config)
    # A set of top-level keys is required:
    for key in ["attrs", "cycledef", "log", "tasks"]:
        assert "is a required property" in errors(with_del(config, key))
    # Additional properties are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(config, "bar", "foo"))


def test_schema_rocoto_workflow_attrs():
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "attrs")
    config = {"realtime": False, "scheduler": "slurm"}
    # Basic spec:
    assert not errors(config)
    # Throttles must be non-negative integers:
    for key in ["corethrottle", "cyclethrottle", "taskthrottle"]:
        assert not errors(with_set(config, 0, key))
        assert not errors(with_set(config, 42, key))
        assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, key))
        assert "'foo' is not of type 'integer'" in errors(with_set(config, "foo", key))
    # The "cyclelifespan" attribute must be a non-negative time:
    for val in [259200, "72:00:00", "3:00:00:00"]:
        assert not errors(with_set(config, val, "cyclelifespan"))
    for val in [-1, "-01:00:00", "foo"]:
        assert "is not valid" in errors(with_set(config, val, "cyclelifespan"))


def test_schema_rocoto_workflow_cycledef():
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    # Basic spec:
    spec = "202311291200 202312011200 06:00:00"
    assert not errors([{"spec": spec}])
    # Spec with step specified as seconds:
    assert not errors([{"spec": "202311291200 202312011200 3600"}])
    # Basic spec with group attribute:
    assert not errors([{"attrs": {"group": "g"}, "spec": spec}])
    # Spec with positive activation offset attribute:
    assert not errors([{"attrs": {"activation_offset": "12:00:00"}, "spec": spec}])
    # Spec with negative activation offset attribute:
    assert not errors([{"attrs": {"activation_offset": "-12:00:00"}, "spec": spec}])
    # Spec with activation offset specified as positive seconds:
    assert not errors([{"attrs": {"activation_offset": 3600}, "spec": spec}])
    # Spec with activation offset specified as negative seconds:
    assert not errors([{"attrs": {"activation_offset": -3600}, "spec": spec}])
    # Property spec is required:
    assert "'spec' is a required property" in errors([{}])
    # Additional properties are not allowed:
    assert "'foo' was unexpected" in errors([{"spec": spec, "foo": "bar"}])
    # Additional attributes are not allowed:
    assert "'foo' was unexpected" in errors([{"attrs": {"foo": "bar"}, "spec": spec}])
    # Bad spec:
    assert "'x 202312011200 06:00:00' is not valid" in errors([{"spec": "x 202312011200 06:00:00"}])
    # Spec with bad activation offset attribute:
    assert "'foo' is not valid" in errors([{"attrs": {"activation_offset": "foo"}, "spec": spec}])


@mark.parametrize("spec", ["60", "x"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_minutes(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"{spec} * * * * *"}])


@mark.parametrize("spec", ["24", "x"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_hours(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"* {spec} * * * *"}])


@mark.parametrize("spec", ["0", "32", "x"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_days(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"* * {spec} * * *"}])


@mark.parametrize("spec", ["0", "13", "x"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_months(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"* * * {spec} * *"}])


@mark.parametrize("spec", ["99", "1899", "10000", "x"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_years(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"* * * * {spec} *"}])


@mark.parametrize("spec", ["7", "Monday"])
def test_schema_rocoto_workflow_cycledef_crontab_like_no_weekdays(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert errors([{"spec": f"* * * * * {spec}"}])


@mark.parametrize(
    "spec",
    ["*", "0", "59", "*/2", "*/999", "1-10", "0,15,30,45", "15-45/5", "15-45/999", "0-29,30-59/2"],
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_minutes(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"{spec} * * * * *"}])


@mark.parametrize(
    "spec",
    ["*", "0", "23", "*/6", "*/999", "1-12", "0,6,12,18", "6-18/3", "6-18/999", "0-12,13-23/3"],
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_hours(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"* {spec} * * * *"}])


@mark.parametrize(
    "spec",
    ["*", "1", "31", "*/2", "*/999", "1-15", "10,20,30", "5-30/5", "5-30/999", "1-15,16-30/2"],
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_days(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"* * {spec} * * *"}])


@mark.parametrize(
    "spec", ["*", "1", "12", "*/2", "*/999", "6-9", "3,6,9,12", "1-6/2", "1-6/999", "1-6,8-12/2"]
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_months(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"* * * {spec} * *"}])


@mark.parametrize(
    "spec",
    [
        "*",
        "1900",
        "2025",
        "9999",
        "*/2",
        "*/999",
        "1990-1999",
        "2000,2011,2017",
        "2000-2100/2",
        "2000-2100/999",
        "2000-2010/2,2011-2019",
    ],
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_years(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"* * * * {spec} *"}])


@mark.parametrize(
    "spec", ["*", "0", "6", "*/2", "*/999", "0-4", "0,2,4", "0-4/2", "0-4/999", "0-2,3-6/2"]
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_weekdays(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": f"* * * * * {spec}"}])


@mark.parametrize(
    "spec",
    [
        # From Rocoto docs:
        "*/15 * * * 2006-2010 *",
        "0 * * * 2006-2010 *",
        "0 */3 * * 2006-2010 *",
        "0 */6 * 1,2 2006-2010 *",
        # From Issue 709:
        "0 0 1 1 1960-1962 *",
    ],
)
def test_schema_rocoto_workflow_cycledef_crontab_like_ok_examples(spec):
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "cycledef")
    assert not errors([{"spec": spec}])


def test_schema_rocoto_task_rewind():
    errors = schema_validator("rocoto", "$defs", "task", "properties", "rewind")
    # Basic specs:
    assert not errors({"sh": {"command": "rm -f /some/file"}})
    assert not errors({"rb": {"command": "true"}})
    # Multiple suffixed entries are ok:
    assert not errors(
        {"rb_a": {"command": "true"}, "sh_b": {"attrs": {"shell": "/bin/bash"}, "command": "ls"}}
    )
    # At least one entry is required:
    assert "should be non-empty" in errors({})
    # Other entries are not allowed:
    assert "'taskdep' does not match any of the regexes" in errors(
        {"taskdep": {"attrs": {"task": "foo"}}}
    )
    # A string is not allowed:
    assert "is not of type 'object'" in errors("rm -f /some/file")


def test_schema_rocoto_task_resources():
    errors = schema_validator("rocoto", "$defs", "task")
    config = {"command": "/bin/true", "nodes": "1:ppn=1", "walltime": "00:01:00"}
    # Basic correctness:
    assert not errors(config)
    # Some top-level keys are required:
    for key in ["command", "walltime"]:
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    assert "is not valid" in errors(with_del(config, "nodes"))
    # Other 'nodes' values are ok (from the Rocoto docs):
    for val in [
        "1:ppn=1",
        "1:ppn=4",
        "10:ppn=4",
        "1:ppn=1+10:ppn=12",
        "1:ppn=1+2:ppn=4+3:ppn=8",
        "1:ppn=1:tpp=12",
        "1:ppn=4:tpp=3",
        "10:ppn=4:tpp=3",
        "1:ppn=1+10:ppn=12",
        "1:ppn=1+2:ppn=4:tpp=4+3:ppn=8:tpp=2",
    ]:
        assert not errors(with_set(config, val, "nodes"))
    # Other 'nodes' values are not ok:
    assert "1 is not of type 'string'" in errors(with_set(config, 1, "nodes"))
    assert "'1' does not match" in errors(with_set(config, "1", "nodes"))
    # 'cores' or 'native' are allowed in place of 'nodes':
    assert not errors(with_set(with_del(config, "nodes"), 8, "cores"))
    assert not errors(with_set(with_del(config, "nodes"), "--slurm options", "native"))
    # 'cores' must be a non-negative integer:
    assert not errors(with_set(config, 8, "cores"))
    assert "-1 is less than the minimum of 0" in errors(with_set(config, -1, "cores"))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors(with_set(config, "a", "foo"))
    # Some values are only ok with or without others:
    assert "should not be" in errors(with_set(with_set(config, "a", "exclusive"), "b", "shared"))
    assert not errors(with_set(config, "a", "exclusive"))
    assert not errors(with_set(config, "b", "shared"))
    assert "should not be" in errors(with_set(with_set(config, "a", "join"), "b", "stdout"))
    assert not errors(with_set(config, "a", "join"))
    assert not errors(with_set(with_set(config, "a", "stdout"), "b", "stderr"))
    assert "'stderr' is a required property" in errors(with_set(config, "a", "stdout"))
    assert "'stdout' is a required property" in errors(with_set(config, "b", "stderr"))
    # Some values must be strings:
    for key in ["account", "exclusive", "memory", "partition", "queue", "shared"]:
        assert "None is not of type 'string'" in errors(with_set(config, None, key))
    # Some values can be compound time strings:
    for key in ["command", "deadline", "jobname", "join", "native", "stderr", "stdout"]:
        assert "is not valid" in errors(with_set(config, None, key))
    # 'walltime' must be non-negative:
    assert "is not valid" in errors(with_set(config, "-01:00:00", "walltime"))


def test_schema_rocoto_workflow_log():
    errors = schema_validator("rocoto", "$defs", "rocoto", "properties", "log")
    # Basic spec:
    assert not errors({"value": "foo"})
    # The "value" property is mandatory:
    assert "'value' is a required property" in errors({"attrs": {"verbosity": 10}})
    # Optional "verbosity" attribute is supported:
    assert not errors({"value": {"cyclestr": {"value": "foo"}}, "attrs": {"verbosity": 10}})
    # Optional "cyclestr" property is supported
    assert not errors({"value": {"cyclestr": {"value": "foo"}}})


# schism


def test_schema_schism():
    config = {
        "namelist": {
            "template_file": "/some/param.nml",
            "template_values": {
                "dt": 100,
            },
        },
        "rundir": "/run",
    }
    errors = schema_validator("schism", "properties", "schism")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_schism_namelist(schism_prop):
    errors = schism_prop("namelist")
    # At least template_file is required:
    assert "'template_file' is a required property" in errors({})
    # Just template_file is ok:
    assert not errors({"template_file": "/path/to/param.nml"})
    # Both template_file and template_values are ok:
    assert not errors(
        {
            "template_file": "/path/to/param.nml",
            "template_values": {"dt": 100},
        }
    )


def test_schema_schism_rundir(schism_prop):
    errors = schism_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# sfc-climo-gen


def test_schema_sfc_climo_gen():
    config = {
        "execution": {"executable": "sfc_climo_gen"},
        "namelist": {"base_file": "/path", "validate": True},
        "rundir": "/run",
    }
    errors = schema_validator("sfc-climo-gen", "properties", "sfc_climo_gen")
    # Basic correctness:
    assert not errors(config)
    # Some top-level keys are required:
    for key in ("execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_sfc_climo_gen_namelist(sfc_climo_gen_prop):
    base_file = {"base_file": "/some/path"}
    update_values = {"update_values": {"config": {"var": "val"}}}
    errors = sfc_climo_gen_prop("namelist")
    # Just base_file is ok:
    assert not errors(base_file)
    # base_file must be a string:
    assert "42 is not of type 'string'\n" in errors({"base_file": 42})
    # Just update_values is ok:
    assert not errors(update_values)
    # config is required with update_values:
    assert "'config' is a required property" in errors({"update_values": {}})
    # A combination of base_file and update_values is ok:
    assert not errors({**base_file, **update_values})
    # At least one is required:
    assert "is not valid" in errors({})


def test_schema_sfc_climo_gen_namelist_update_values(sfc_climo_gen_prop):
    errors = sfc_climo_gen_prop("namelist", "properties", "update_values", "properties", "config")
    # array, boolean, number, and string values are ok:
    assert not errors({"array": [1, 2, 3], "bool": True, "int": 42, "float": 3.14, "string": "foo"})
    # Other types are not, e.g.:
    assert "None is not of type 'array', 'boolean', 'number', 'string'\n" in errors({"null": None})
    # No minimum number of entries is required:
    assert not errors({})


def test_schema_sfc_climo_gen_rundir(sfc_climo_gen_prop):
    errors = sfc_climo_gen_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# shave


def test_schema_shave():
    config = {
        "config": {
            "input_grid_file": "/path/to/input_grid_file",
            "output_grid_file": "/path/to/output_grid_file",
            "nx": 42,
            "ny": 42,
            "nhalo": 1,
        },
        "execution": {"executable": "shave"},
        "rundir": "/run",
    }
    errors = schema_validator("shave", "properties", "shave")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("config", "execution", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_shave_config_properties():
    # Get errors function from schema_validator
    errors = schema_validator("shave", "properties", "shave", "properties", "config")
    for key in ("input_grid_file", "nx", "ny", "nhalo"):
        # All config keys are required:
        assert f"'{key}' is a required property" in errors({})
        if key == "input_grid_file":
            # A string value is ok for input_grid_file:
            assert "not of type 'string'" in str(errors({key: 42}))
        else:
            # nx, ny, and nhalo must be integers >= their respective minimum values:
            keyvals = {"nx": 1, "ny": 1, "nhalo": 0}
            minval = keyvals[key]
            assert "not of type 'integer'" in str(errors({key: "/path/"}))
            assert f"{minval - 1} is less than the minimum of {minval}" in str(
                errors({key: minval - 1})
            )
        # It is an error for the value to be a floating-point value:
        assert "not of type" in str(errors({key: 3.14}))
        # It is an error not to supply a value:
        assert "None is not of type" in str(errors({key: None}))


def test_schema_shave_rundir(shave_prop):
    errors = shave_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# ungrib


def test_schema_ungrib():
    config = {
        "execution": {"executable": "/some/ungrib.exe"},
        "gribfiles": ["/some/gfs.t12z.pgrb2.0p25.f000"],
        "rundir": "/run",
        "start": "2025-07-31T00:00:00",
        "step": "06:00:00",
        "stop": "2025-07-31T12:00:00",
        "vtable": "/some/Vtable.GFS",
    }
    errors = schema_validator("ungrib", "properties", "ungrib")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("execution", "gribfiles", "rundir", "vtable"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})
    # An int can be specified for 'step':
    assert not errors(with_set(config, 6, "step"))
    # A timedelta can be specified for 'step':
    assert not errors(with_set(config, timedelta(hours=6), "step"))
    # The 'step' value, if an int, must be positive:
    assert "0 is less than the minimum of 1" in errors(with_set(config, 0, "step"))


def test_schema_ungrib_rundir(ungrib_prop):
    errors = ungrib_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# upp


def test_schema_upp():
    config = {
        "control_file": "/path/to/postxconfig-NT.txt",
        "execution": {
            "batchargs": {
                "cores": 1,
                "walltime": "00:01:00",
            },
            "executable": "/path/to/upp.exe",
        },
        "namelist": {
            "base_file": "/path/to/base.nml",
            "update_values": {
                "model_inputs": {
                    "grib": "grib2",
                },
                "nampgb": {
                    "kpo": 3,
                },
            },
            "validate": True,
        },
        "rundir": "/path/to/run",
    }
    errors = schema_validator("upp", "properties", "upp")
    # Basic correctness:
    assert not errors(config)
    # Some top-level keys are required:
    for key in ("control_file", "execution", "namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Other top-level keys are optional:
    assert not errors({**config, "files_to_copy": {"dst": "src"}})
    assert not errors({**config, "files_to_link": {"dst": "src"}})
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_upp_control_file(upp_prop):
    errors = upp_prop("control_file")
    # A string value is required:
    assert "is not of type 'string'" in errors(None)


def test_schema_upp_namelist(upp_prop):
    maxpathlen = 256
    errors = upp_prop("namelist")
    # At least one of base_file or update_values is required:
    assert "is not valid" in errors({})
    # Just base_file is ok:
    assert not errors({"base_file": "/path/to/base.nml"})
    # Just update_values is ok:
    assert not errors({"update_values": {"model_inputs": {"grib": "grib2"}}})
    # Both base_file and update_values are ok:
    assert not errors(
        {"base_file": "/path/to/base.nml", "update_values": {"model_inputs": {"grib": "grib2"}}}
    )
    # Only two specific namelists are allowed:
    assert "Additional properties are not allowed" in errors(
        {"udpate_values": {"another_namelist": {}}}
    )
    # model_inputs: datestr requires a specific format:
    assert not errors({"update_values": {"model_inputs": {"datestr": "2024-05-06_12:00:00"}}})
    assert "does not match" in errors(
        {"update_values": {"model_inputs": {"datestr": "2024-05-06T12:00:00"}}}
    )
    # model_inputs: String pathnames have a max length:
    for key in ["filename", "filenameflat", "filenameflux"]:
        assert not errors({"update_values": {"model_inputs": {key: "c" * maxpathlen}}})
        assert "too long" in errors(
            {"update_values": {"model_inputs": {key: "c" * (maxpathlen + 1)}}}
        )
        assert "not of type 'string'" in errors({"update_values": {"model_inputs": {key: 42}}})
    # model_inputs: Only one grib value is supported:
    assert "not one of ['grib2']" in errors({"update_values": {"model_inputs": {"grib": "grib1"}}})
    assert "not of type 'string'" in errors({"update_values": {"model_inputs": {"grib": 42}}})
    # model_inputs: Only certain ioform values are supported:
    assert "not one of ['binarynemsio', 'netcdf', 'netcdfpara']" in errors(
        {"update_values": {"model_inputs": {"ioform": "jpg"}}}
    )
    # model_inputs: Only certain modelname values are supported:
    assert "not one of ['FV3R', '3DRTMA', 'GFS', 'RAPR', 'NMM']" in errors(
        {"update_values": {"model_inputs": {"modelname": "foo"}}}
    )
    # model_inputs: Only certain submodelname values are supported:
    assert "not one of ['MPAS', 'RTMA']" in errors(
        {"update_values": {"model_inputs": {"submodelname": "foo"}}}
    )
    # model_inputs: No other keys are supported:
    assert "Additional properties are not allowed" in errors(
        {"update_values": {"model_inputs": {"something": "else"}}}
    )
    # nampgb: Some boolean keys are supported:
    for key in [
        "aqf_on",
        "d2d_chem",
        "gccpp_on",
        "gocart_on",
        "gtg_on",
        "hyb_sigp",
        "method_blsn",
        "nasa_on",
        "popascal",
        "rdaod",
        "slrutah_on",
        "write_ifi_debug_files",
    ]:
        assert not errors({"update_values": {"nampgb": {key: True}}})
        assert "not of type 'boolean'" in errors({"update_values": {"nampgb": {key: 42}}})
    # nampgb: String pathnames have a max length:
    for key in ["filenameaer"]:
        assert not errors({"update_values": {"nampgb": {key: "c" * maxpathlen}}})
        assert "too long" in errors({"update_values": {"nampgb": {key: "c" * (maxpathlen + 1)}}})
        assert "not of type 'string'" in errors({"update_values": {"nampgb": {key: 42}}})
    # nampgb: Some integer keys are supported:
    for key in ["kpo", "kpv", "kth", "numx"]:
        assert not errors({"update_values": {"nampgb": {key: 42}}})
        assert "not of type 'integer'" in errors({"update_values": {"nampgb": {key: True}}})
    # nampgb: Some arrays of numbers are supported:
    nitems = 70
    for key in ["po", "pv", "th"]:
        assert not errors({"update_values": {"nampgb": {key: [3.14] * nitems}}})
        assert "too long" in errors({"update_values": {"nampgb": {key: [3.14] * (nitems + 1)}}})
        assert "not of type 'number'" in errors(
            {"update_values": {"nampgb": {key: [True] * nitems}}}
        )
    # nampgb: Only one vtimeunits value is supported:
    assert "not one of ['FMIN']" in errors({"update_values": {"nampgb": {"vtimeunits": "FOO"}}})
    # nampgb: No other keys are supported:
    assert "Additional properties are not allowed" in errors(
        {"update_values": {"nampgb": {"something": "else"}}}
    )


def test_schema_upp_rundir(upp_prop):
    errors = upp_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)


# ww3


def test_schema_ww3():
    config = {
        "namelist": {
            "template_file": "/some/ww3_shel.nml",
            "template_values": {
                "input_forcing_winds": "C",
            },
        },
        "rundir": "/run",
    }
    errors = schema_validator("ww3", "properties", "ww3")
    # Basic correctness:
    assert not errors(config)
    # All top-level keys are required:
    for key in ("namelist", "rundir"):
        assert f"'{key}' is a required property" in errors(with_del(config, key))
    # Additional top-level keys are not allowed:
    assert "Additional properties are not allowed" in errors({**config, "foo": "bar"})


def test_schema_ww3_namelist(ww3_prop):
    errors = ww3_prop("namelist")
    # At least template_file is required:
    assert "'template_file' is a required property" in errors({})
    # Just template_file is ok:
    assert not errors({"template_file": "/path/to/ww3_shel.nml"})
    # Both template_file and template_values are ok:
    assert not errors(
        {
            "template_file": "/path/to/ww3_shel.nml",
            "template_values": {"input_forcing_winds": "C"},
        }
    )


def test_schema_ww3_rundir(ww3_prop):
    errors = ww3_prop("rundir")
    # Must be a string:
    assert not errors("/some/path")
    assert "42 is not of type 'string'\n" in errors(42)
