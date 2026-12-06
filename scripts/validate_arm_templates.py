"""Offline checks for the WIT instructor VM ARM templates (no Azure access needed).

Usage (from the repository root):
    python scripts/validate_arm_templates.py

Checks each customized template in infrastructure/templates/ for:
  - valid JSON, the ARM deployment-template schema and balanced template expressions
  - parameters and variables that are referenced but not declared (or declared but unused)
  - dependsOn entries that point at resources the template does not declare
  - the project's rules: no public IP address, no NSG rule allowing inbound traffic,
    required tags on every resource, Standard SSD OS disk, Canada East default,
    no default for secure parameters, SSH keys only for Ubuntu, approved image
  - the shared network: the VM's NIC joins the existing snet-instructor subnet through the
    subnetId parameter; the template creates no VNet, subnet or NSG, so deploying or
    deleting a VM cannot change or delete vnet-wit-main
  - distinct default VM and NIC names for the two templates
  - the unmodified Microsoft originals (SHA-256 of the upstream files)

It does not replace Azure's own validation: `az deployment group validate` or what-if,
and the first real deployment, still check quota, size availability and the providers.
Exit code 0 when every check passes, 1 otherwise. Uses the standard library only.
"""

import argparse
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "infrastructure" / "templates"

DEPLOYMENT_SCHEMA = (
    "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#"
)
REQUIRED_TAGS = {"Project": "WIT", "Department": "IT", "Environment": "Demo", "CostCenter": "IT"}
DEFAULT_LOCATION = "canadaeast"
OS_DISK_TYPE = "StandardSSD_LRS"
# The only network resource a VM template may create: its own NIC in the shared subnet.
SHARED_NETWORK_ALLOWED = "Microsoft.Network/networkInterfaces"
# API versions checked against the published ARM schemas for these resource types.
API_VERSIONS = {
    "Microsoft.Network/networkInterfaces": "2024-07-01",
    "Microsoft.Compute/virtualMachines": "2024-07-01",
    "Microsoft.Compute/virtualMachines/extensions": "2024-07-01",
    "Microsoft.DevTestLab/schedules": "2018-09-15",
}

# Unmodified upstream files (Azure/azure-quickstart-templates), see THIRD-PARTY-NOTICES.md
ORIGINALS = {
    "windows-server-2019": "1b2ede07b5bbce0dc8534ae146fab5594812316d15c7293ade103e1c6cfd0307",
    "ubuntu-2204": "1fd87a12d53d5a011637a7667067e7dc6f8777cb5f5ff7dbfae348f2cbfa7b33",
}

PROFILES = {
    "windows-server-2019": {
        "vm_name": "vm-wit-win2019",
        "vm_size": "Standard_D2als_v6",
        "image": {"publisher": "MicrosoftWindowsServer", "offer": "WindowsServer"},
        "os_versions_prefix": "2019-datacenter-",
    },
    "ubuntu-2204": {
        "vm_name": "vm-wit-ubuntu",
        "vm_size": "Standard_D2als_v6",
        "image": {
            "publisher": "Canonical",
            "offer": "0001-com-ubuntu-server-jammy",
            "sku": "22_04-lts-gen2",
            "version": "latest",
        },
    },
}

PARAMETER_REF = re.compile(r"parameters\('([^']+)'\)")
VARIABLE_REF = re.compile(r"variables\('([^']+)'\)")
RESOURCE_ID = re.compile(r"^\[resourceId\('([^']+)',\s*(.+)\)\]$")


def walk(node, path=""):
    """Yield (path, key, value) for every dict entry and list item in a JSON document."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield path, key, value
            yield from walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield path, index, value
            yield from walk(value, f"{path}[{index}]")


def expressions(node):
    """All template expressions ("[...]" strings; "[[" is an escaped literal)."""
    for _path, _key, value in walk(node):
        if isinstance(value, str) and value.startswith("[") and not value.startswith("[["):
            yield value


def balanced(expression: str) -> bool:
    """Parentheses and single-quoted strings are balanced ('' is an escaped quote)."""
    if not expression.endswith("]"):
        return False
    depth, quoted, i = 0, False, 1
    body = expression[1:-1]
    while i <= len(body):
        char = body[i - 1]
        if quoted:
            if char == "'":
                if i < len(body) and body[i] == "'":
                    i += 1  # escaped quote inside a string
                else:
                    quoted = False
        elif char == "'":
            quoted = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return False
        i += 1
    return depth == 0 and not quoted


def check_structure(template: dict) -> list[str]:
    problems = []
    if template.get("$schema") != DEPLOYMENT_SCHEMA:
        problems.append("$schema is not the 2019-04-01 deployment template schema")
    for key in ("contentVersion", "parameters", "variables", "resources", "outputs"):
        if key not in template:
            problems.append(f"missing top-level '{key}'")
    source = template.get("metadata", {}).get("source", {})
    for key in ("repository", "path", "commit", "license"):
        if not source.get(key):
            problems.append(f"metadata.source.{key} missing (Microsoft source attribution)")

    parameters = template.get("parameters", {})
    variables = template.get("variables", {})
    used_parameters, used_variables = set(), set()
    for expression in expressions(template):
        if not balanced(expression):
            problems.append(f"unbalanced expression: {expression}")
        used_parameters.update(PARAMETER_REF.findall(expression))
        used_variables.update(VARIABLE_REF.findall(expression))
    for name in sorted(used_parameters - parameters.keys()):
        problems.append(f"parameter '{name}' is referenced but not declared")
    for name in sorted(used_variables - variables.keys()):
        problems.append(f"variable '{name}' is referenced but not declared")
    for name in sorted(parameters.keys() - used_parameters):
        problems.append(f"parameter '{name}' is declared but never used")
    for name in sorted(variables.keys() - used_variables):
        problems.append(f"variable '{name}' is declared but never used")

    for name, parameter in parameters.items():
        allowed = parameter.get("allowedValues")
        default = parameter.get("defaultValue")
        if allowed and default is not None and default not in allowed:
            problems.append(f"default of '{name}' is not one of its allowedValues")
        if parameter.get("type", "").lower() in {"securestring", "secureobject"}:
            if "defaultValue" in parameter:
                problems.append(f"secure parameter '{name}' must not have a default value")

    declared = {(r.get("type"), r.get("name")) for r in template.get("resources", [])}
    for resource in template.get("resources", []):
        rtype = resource.get("type")
        if API_VERSIONS.get(rtype) != resource.get("apiVersion"):
            problems.append(f"{rtype}: apiVersion {resource.get('apiVersion')} not approved")
        for dependency in resource.get("dependsOn", []):
            match = RESOURCE_ID.match(dependency)
            if not match:
                problems.append(f"{rtype}: dependsOn is not a resourceId(): {dependency}")
                continue
            dep_type, args = match.group(1), [a.strip() for a in match.group(2).split(",")]
            dep_name = f"[{args[0]}]" if len(args) == 1 else None
            if dep_name and (dep_type, dep_name) not in declared:
                problems.append(f"{rtype}: depends on {dep_type} {dep_name}, not in template")
    return problems


def check_rules(template: dict, profile: dict) -> list[str]:
    problems = []
    parameters = template.get("parameters", {})
    resources = template.get("resources", [])

    def default(name):
        return parameters.get(name, {}).get("defaultValue")

    # Public exposure
    for resource in resources:
        if resource.get("type") == "Microsoft.Network/publicIPAddresses":
            problems.append("template creates a public IP address")
    for path, key, value in walk(template):
        if key == "publicIPAddress":
            problems.append(f"public IP association at {path}")
        if key == "securityRules":
            for rule in value:
                props = rule.get("properties", {})
                if props.get("direction") == "Inbound" and props.get("access") == "Allow":
                    problems.append(f"NSG rule '{rule.get('name')}' allows inbound traffic")
    if any(r.get("type", "").startswith("Microsoft.Storage/") for r in resources):
        problems.append("template creates a storage account (use managed boot diagnostics)")

    # Defaults, names and tags
    if default("vmName") != profile["vm_name"]:
        problems.append(f"vmName default should be {profile['vm_name']}")
    if default("vmSize") != profile["vm_size"]:
        problems.append(f"vmSize default should be {profile['vm_size']}")
    if default("location") != DEFAULT_LOCATION:
        problems.append(f"location default should be {DEFAULT_LOCATION}")
    if default("tags") != REQUIRED_TAGS:
        problems.append(f"tags default should be {REQUIRED_TAGS}")
    for resource in resources:
        if resource.get("tags") != "[parameters('tags')]":
            problems.append(f"{resource.get('type')} is not tagged with parameters('tags')")
    if "parameters('vmName')" not in str(default("networkInterfaceName")):
        problems.append("networkInterfaceName default should be derived from vmName")

    # Shared network: only the VM's own NIC; the subnet is referenced, never created
    for resource in resources:
        rtype = resource.get("type", "")
        if rtype.startswith("Microsoft.Network/") and rtype != SHARED_NETWORK_ALLOWED:
            problems.append(f"template creates {rtype}: the shared network must only be referenced")
    subnet_param = parameters.get("subnetId")
    if not subnet_param or subnet_param.get("type") != "string":
        problems.append("subnetId must be a string parameter (the existing subnet's resource ID)")
    elif "defaultValue" in subnet_param:
        problems.append("subnetId must not have a default (no hard-coded subscription or network)")
    nics = [r for r in resources if r.get("type") == SHARED_NETWORK_ALLOWED]
    for nic in nics:
        for config in nic.get("properties", {}).get("ipConfigurations", []):
            subnet = config.get("properties", {}).get("subnet", {}).get("id")
            if subnet != "[parameters('subnetId')]":
                problems.append(
                    f"NIC must join the subnet from parameters('subnetId'), not {subnet}"
                )

    # Virtual machine
    vms = [r for r in resources if r.get("type") == "Microsoft.Compute/virtualMachines"]
    if len(vms) != 1:
        return problems + [f"expected one virtual machine, found {len(vms)}"]
    vm = vms[0]["properties"]
    storage = vm.get("storageProfile", {})
    if storage.get("osDisk", {}).get("managedDisk", {}).get("storageAccountType") != OS_DISK_TYPE:
        problems.append(f"OS disk must be {OS_DISK_TYPE}")
    if storage.get("dataDisks"):
        problems.append("template adds data disks")
    if vm.get("diagnosticsProfile", {}).get("bootDiagnostics", {}).get("storageUri"):
        problems.append("boot diagnostics should use managed storage (no storageUri)")

    image = storage.get("imageReference")
    if isinstance(image, str):
        image = template["variables"].get(VARIABLE_REF.search(image).group(1))
    for key, value in profile["image"].items():
        if image.get(key) != value:
            problems.append(f"image {key} should be {value}, found {image.get(key)}")

    os_profile = vm.get("osProfile", {})
    if "os_versions_prefix" in profile:  # Windows
        versions = parameters.get("OSVersion", {}).get("allowedValues", [])
        if not versions or not all(v.startswith(profile["os_versions_prefix"]) for v in versions):
            problems.append("OSVersion must allow Windows Server 2019 Datacenter images only")
        if image.get("sku") != "[parameters('OSVersion')]":
            problems.append("Windows image SKU must come from OSVersion")
        if parameters.get("adminPassword", {}).get("type") != "securestring":
            problems.append("adminPassword must be a securestring parameter")
        if os_profile.get("adminPassword") != "[parameters('adminPassword')]":
            problems.append("adminPassword must come from the secure parameter")
    else:  # Ubuntu
        if "adminPassword" in os_profile:
            problems.append("Ubuntu osProfile must not set adminPassword")
        if any("password" in name.lower() for name in parameters):
            problems.append("Ubuntu template must not have a password parameter")
        linux = os_profile.get("linuxConfiguration")
        if isinstance(linux, str):
            match = VARIABLE_REF.fullmatch(linux.strip("[]"))
            linux = template["variables"].get(match.group(1)) if match else None
        if not isinstance(linux, dict) or linux.get("disablePasswordAuthentication") is not True:
            problems.append("Ubuntu must always set disablePasswordAuthentication: true")
        elif not linux.get("ssh", {}).get("publicKeys"):
            problems.append("Ubuntu must configure an SSH public key")
    return problems


def check_pair(templates: dict[str, dict]) -> list[str]:
    """Both templates can share snet-instructor: their default names must not collide."""
    problems = []
    for name in ("vmName", "networkInterfaceName"):
        values = []
        for template in templates.values():
            value = template["parameters"].get(name, {}).get("defaultValue")
            if name != "vmName":  # derived names: resolve against the default vmName
                vm_name = template["parameters"]["vmName"]["defaultValue"]
                value = str(value).replace("parameters('vmName')", vm_name)
            values.append(value)
        if len(set(values)) != len(values):
            problems.append(f"default {name} values of the two templates are not distinct")
    return problems


def check_original(folder: str, directory: Path = TEMPLATES) -> list[str]:
    path = directory / folder / "azuredeploy.original.json"
    if not path.is_file():
        return [f"{folder}: original Microsoft template missing"]
    if sha256(path.read_bytes()).hexdigest() != ORIGINALS[folder]:
        return [f"{folder}: azuredeploy.original.json differs from the upstream file"]
    return []


def check_example_parameters(folder: str, template: dict, directory: Path = TEMPLATES) -> list:
    path = directory / folder / "azuredeploy.parameters.example.json"
    if not path.is_file():
        return [f"{folder}: azuredeploy.parameters.example.json missing"]
    example = json.loads(path.read_text())
    problems = []
    for name, entry in example.get("parameters", {}).items():
        declared = template["parameters"].get(name)
        if declared is None:
            problems.append(f"{folder}: example parameter '{name}' is not in the template")
        elif declared.get("type", "").lower().startswith("secure"):
            problems.append(f"{folder}: example file must not contain secure parameter '{name}'")
        if "private key" in str(entry.get("value", "")).lower() or "BEGIN" in str(entry):
            problems.append(f"{folder}: example parameter '{name}' looks like a private key")
    return problems


def validate(directory: Path = TEMPLATES) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    templates = {}
    for folder, profile in PROFILES.items():
        problems = check_original(folder, directory)
        path = directory / folder / "azuredeploy.json"
        try:
            template = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            results[folder] = problems + [f"cannot read azuredeploy.json: {exc}"]
            continue
        problems += check_structure(template)
        problems += check_rules(template, profile)
        problems += check_example_parameters(folder, template, directory)
        templates[folder] = template
        results[folder] = problems
    if len(templates) == len(PROFILES):
        results["both templates"] = check_pair(templates)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--templates", type=Path, default=TEMPLATES, help="templates folder")
    args = parser.parse_args(argv)
    results = validate(args.templates)
    failed = False
    for name, problems in results.items():
        if problems:
            failed = True
            print(f"{name}: {len(problems)} problem(s)")
            for problem in problems:
                print(f"  - {problem}")
        else:
            print(f"{name}: OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
