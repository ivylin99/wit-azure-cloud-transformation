"""scripts/validate_arm_templates.py and the instructor VM templates it checks."""

import copy
import json
import shutil
from hashlib import sha256

import pytest

import validate_arm_templates as arm

FOLDERS = list(arm.PROFILES)


SUBNET_ID = (
    "/subscriptions/<subscription-id>/resourceGroups/rg-wit-network/providers/"
    "Microsoft.Network/virtualNetworks/vnet-wit-main/subnets/snet-instructor"
)


def load(folder, name="azuredeploy.json"):
    return json.loads((arm.TEMPLATES / folder / name).read_text())


def resource(template, rtype):
    return next(r for r in template["resources"] if r["type"] == rtype)


@pytest.fixture
def templates_copy(tmp_path):
    """A writable copy of infrastructure/templates (the real files are never changed)."""
    target = tmp_path / "templates"
    shutil.copytree(arm.TEMPLATES, target)
    return target


def test_repository_templates_pass_every_check():
    results = arm.validate()
    assert set(results) == {*FOLDERS, "both templates"}
    assert all(problems == [] for problems in results.values()), results


def test_cli_exit_code(templates_copy, capsys):
    assert arm.main(["--templates", str(templates_copy)]) == 0
    assert "OK" in capsys.readouterr().out
    (templates_copy / "ubuntu-2204" / "azuredeploy.json").write_text("{ not json")
    assert arm.main(["--templates", str(templates_copy)]) == 1


@pytest.mark.parametrize("folder", FOLDERS)
def test_originals_are_the_unmodified_upstream_files(folder):
    original = arm.TEMPLATES / folder / "azuredeploy.original.json"
    assert sha256(original.read_bytes()).hexdigest() == arm.ORIGINALS[folder]
    assert arm.check_original(folder) == []


def test_changed_original_is_detected(templates_copy):
    original = templates_copy / "windows-server-2019" / "azuredeploy.original.json"
    original.write_text(original.read_text().replace("simple-vm", "edited-vm"))
    assert arm.check_original("windows-server-2019", templates_copy)


@pytest.mark.parametrize("folder", FOLDERS)
def test_microsoft_originals_fail_the_project_rules(folder):
    """The checks are meaningful: the originals' public exposure is reported."""
    problems = " ".join(
        arm.check_rules(load(folder, "azuredeploy.original.json"), arm.PROFILES[folder])
    )
    assert "public IP address" in problems
    assert "allows inbound traffic" in problems
    assert "tags" in problems


@pytest.mark.parametrize("folder", FOLDERS)
def test_no_public_ip_and_no_inbound_path(folder):
    template = load(folder)
    text = json.dumps(template)
    assert "publicIPAddress" not in text
    assert "dnsLabelPrefix" not in text
    assert "securityRules" not in text  # inbound rules live only on the shared nsg-wit-instructor


@pytest.mark.parametrize("folder", FOLDERS)
def test_vm_joins_the_existing_shared_subnet(folder):
    """The template references snet-instructor; it never creates or owns the network."""
    template = load(folder)
    network = [
        r["type"] for r in template["resources"] if r["type"].startswith("Microsoft.Network/")
    ]
    assert network == ["Microsoft.Network/networkInterfaces"]
    subnet = template["parameters"]["subnetId"]
    assert subnet["type"] == "string"
    assert "defaultValue" not in subnet  # no hard-coded subscription or network
    assert "snet-instructor" in subnet["metadata"]["description"]
    nic = resource(template, "Microsoft.Network/networkInterfaces")
    assert nic["properties"]["ipConfigurations"][0]["properties"]["subnet"] == {
        "id": "[parameters('subnetId')]"
    }
    assert "dependsOn" not in nic
    for old in ("virtualNetworkName", "subnetName", "networkSecurityGroupName", "addressPrefix"):
        assert old not in template["parameters"]


@pytest.mark.parametrize("folder", FOLDERS)
def test_deleting_the_vm_only_deletes_its_own_nic_and_disk(folder):
    vm = resource(load(folder), "Microsoft.Compute/virtualMachines")["properties"]
    assert vm["storageProfile"]["osDisk"]["deleteOption"] == "Delete"
    (nic,) = vm["networkProfile"]["networkInterfaces"]
    assert (
        nic["id"]
        == "[resourceId('Microsoft.Network/networkInterfaces', parameters('networkInterfaceName'))]"
    )
    assert nic["properties"]["deleteOption"] == "Delete"


@pytest.mark.parametrize("folder", FOLDERS)
def test_every_resource_is_tagged_with_the_required_tags(folder):
    template = load(folder)
    assert template["parameters"]["tags"]["defaultValue"] == {
        "Project": "WIT",
        "Department": "IT",
        "Environment": "Demo",
        "CostCenter": "IT",
    }
    assert all(r["tags"] == "[parameters('tags')]" for r in template["resources"])


@pytest.mark.parametrize("folder", FOLDERS)
def test_defaults_disk_and_cost_controls(folder):
    template = load(folder)
    params = template["parameters"]
    assert params["location"]["defaultValue"] == "canadaeast"
    assert params["vmName"]["defaultValue"] == arm.PROFILES[folder]["vm_name"]
    assert params["vmSize"]["defaultValue"] == arm.PROFILES[folder]["vm_size"]
    # Auto-shutdown stays available but is off by default (needs Microsoft.DevTestLab)
    assert params["autoShutdownEnabled"]["defaultValue"] is False
    schedule = resource(template, "Microsoft.DevTestLab/schedules")
    assert schedule["condition"] == "[parameters('autoShutdownEnabled')]"
    assert params["vmSize"]["defaultValue"] in template["variables"]["nvmeOnlySizes"]
    vm = next(r for r in template["resources"] if r["type"] == "Microsoft.Compute/virtualMachines")
    storage = vm["properties"]["storageProfile"]
    assert storage["osDisk"]["managedDisk"]["storageAccountType"] == "StandardSSD_LRS"
    assert storage["osDisk"]["deleteOption"] == "Delete"
    assert "dataDisks" not in storage
    nic = vm["properties"]["networkProfile"]["networkInterfaces"][0]
    assert nic["properties"]["deleteOption"] == "Delete"
    assert vm["properties"]["diagnosticsProfile"]["bootDiagnostics"] == {"enabled": True}
    # NVMe-only sizes get the NVMe controller; every NVMe-only size is an allowed size
    nvme = template["variables"]["nvmeOnlySizes"]
    assert set(nvme) <= set(params["vmSize"]["allowedValues"])
    assert "NVMe" in storage["diskControllerType"]


def test_windows_image_and_secure_password():
    template = load("windows-server-2019")
    params = template["parameters"]
    assert template["variables"]["imageReference"] == {
        "publisher": "MicrosoftWindowsServer",
        "offer": "WindowsServer",
        "sku": "[parameters('OSVersion')]",
        "version": "latest",
    }
    assert params["OSVersion"]["defaultValue"] == "2019-datacenter-gensecond"
    assert all(v.startswith("2019-datacenter-") for v in params["OSVersion"]["allowedValues"])
    password = params["adminPassword"]
    assert password["type"] == "securestring"
    assert "defaultValue" not in password
    assert password["minLength"] >= 12
    assert "defaultValue" not in params["adminUsername"]
    assert params["computerName"]["maxLength"] == 15


def test_ubuntu_ssh_key_only():
    template = load("ubuntu-2204")
    params = template["parameters"]
    assert not any("password" in name.lower() for name in params)
    assert "authenticationType" not in params
    assert "defaultValue" not in params["adminPublicKey"]
    linux = template["variables"]["linuxConfiguration"]
    assert linux["disablePasswordAuthentication"] is True
    assert linux["ssh"]["publicKeys"][0]["keyData"] == "[parameters('adminPublicKey')]"
    vm = next(r for r in template["resources"] if r["type"] == "Microsoft.Compute/virtualMachines")
    os_profile = vm["properties"]["osProfile"]
    assert "adminPassword" not in os_profile
    assert os_profile["linuxConfiguration"] == "[variables('linuxConfiguration')]"
    assert template["variables"]["imageReference"] == {
        "publisher": "Canonical",
        "offer": "0001-com-ubuntu-server-jammy",
        "sku": "22_04-lts-gen2",
        "version": "latest",
    }


def test_default_names_do_not_conflict_in_the_shared_subnet():
    windows, ubuntu = load("windows-server-2019"), load("ubuntu-2204")
    assert arm.check_pair({"w": windows, "u": ubuntu}) == []
    clash = copy.deepcopy(ubuntu)
    clash["parameters"]["vmName"]["defaultValue"] = "vm-wit-win2019"
    problems = " ".join(arm.check_pair({"w": windows, "u": clash}))
    assert "default vmName values" in problems
    assert "default networkInterfaceName values" in problems


@pytest.mark.parametrize(
    ("folder", "mutate", "expected"),
    [
        (
            "ubuntu-2204",
            lambda t: t["resources"].append(
                {"type": "Microsoft.Network/publicIPAddresses", "tags": "[parameters('tags')]"}
            ),
            "public IP address",
        ),
        (
            "windows-server-2019",
            lambda t: t["resources"].append(
                {
                    "type": "Microsoft.Network/networkSecurityGroups",
                    "tags": "[parameters('tags')]",
                    "properties": {
                        "securityRules": [
                            {
                                "name": "rdp",
                                "properties": {"direction": "Inbound", "access": "Allow"},
                            }
                        ]
                    },
                }
            ),
            "allows inbound traffic",
        ),
        (
            "ubuntu-2204",
            lambda t: t["resources"].append(
                {"type": "Microsoft.Network/virtualNetworks", "tags": "[parameters('tags')]"}
            ),
            "the shared network must only be referenced",
        ),
        (
            "windows-server-2019",
            lambda t: t["parameters"]["subnetId"].update(defaultValue="/subscriptions/x"),
            "subnetId must not have a default",
        ),
        (
            "ubuntu-2204",
            lambda t: resource(t, "Microsoft.Network/networkInterfaces")["properties"][
                "ipConfigurations"
            ][0]["properties"]["subnet"].update(id="[variables('otherSubnet')]"),
            "NIC must join the subnet from parameters('subnetId')",
        ),
        (
            "ubuntu-2204",
            lambda t: t["variables"]["linuxConfiguration"].update(
                disablePasswordAuthentication=False
            ),
            "disablePasswordAuthentication",
        ),
        (
            "windows-server-2019",
            lambda t: t["parameters"]["adminPassword"].update(defaultValue="Not-a-real-1"),
            "must not have a default value",
        ),
        (
            "windows-server-2019",
            lambda t: resource(t, "Microsoft.Compute/virtualMachines").pop("tags"),
            "is not tagged",
        ),
        (
            "ubuntu-2204",
            lambda t: resource(t, "Microsoft.Compute/virtualMachines")["properties"][
                "storageProfile"
            ]["osDisk"]["managedDisk"].update(storageAccountType="Standard_LRS"),
            "OS disk must be StandardSSD_LRS",
        ),
        (
            "windows-server-2019",
            lambda t: t["parameters"]["OSVersion"]["allowedValues"].append("2022-datacenter-g2"),
            "Windows Server 2019 Datacenter images only",
        ),
    ],
)
def test_rule_violations_are_reported(folder, mutate, expected):
    template = load(folder)
    mutate(template)
    problems = arm.check_structure(template) + arm.check_rules(template, arm.PROFILES[folder])
    assert any(expected in problem for problem in problems), problems


def test_structure_checks_catch_broken_references():
    template = load("ubuntu-2204")
    resource(template, "Microsoft.Compute/virtualMachines/extensions")["dependsOn"] = [
        "[resourceId('Microsoft.Network/virtualNetworks', parameters('missingVnet'))]"
    ]
    template["outputs"]["broken"] = {"type": "string", "value": "[concat('a', variables('x')"}
    problems = " ".join(arm.check_structure(template))
    assert "parameter 'missingVnet' is referenced but not declared" in problems
    assert "not in template" in problems
    assert "unbalanced expression" in problems


@pytest.mark.parametrize(
    "expression",
    ["[format('{0}-vnet', parameters('vmName'))]", "[concat('it''s', 'x')]"],
)
def test_balanced_expressions(expression):
    assert arm.balanced(expression)


@pytest.mark.parametrize("folder", FOLDERS)
def test_example_parameters_hold_no_secrets(folder, templates_copy):
    example = load(folder, "azuredeploy.parameters.example.json")
    assert "adminPassword" not in example["parameters"]
    assert example["parameters"]["adminUsername"]["value"].startswith("<")
    assert example["parameters"]["subnetId"]["value"] == SUBNET_ID
    assert arm.check_example_parameters(folder, load(folder)) == []
    path = templates_copy / folder / "azuredeploy.parameters.example.json"
    example["parameters"]["adminPassword"] = {"value": "Not-a-real-1"}
    path.write_text(json.dumps(example))
    # Windows: a secure parameter; Ubuntu: a parameter the template does not have
    assert arm.check_example_parameters(folder, load(folder), templates_copy)


def test_microsoft_attribution_is_kept():
    notices = (arm.TEMPLATES / "THIRD-PARTY-NOTICES.md").read_text()
    assert "The MIT License (MIT)" in notices
    assert "Copyright (c) 2015 Microsoft Azure" in notices
    for folder in FOLDERS:
        source = load(folder)["metadata"]["source"]
        assert source["repository"] == "https://github.com/Azure/azure-quickstart-templates"
        assert source["commit"] in notices
