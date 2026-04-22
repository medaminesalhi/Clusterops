from __future__ import annotations

from typing import Any, Dict, List, Optional
from bson import ObjectId

from services.runtime_check_service import runtime_check_service
from services.vagrant_service import vagrant_service


class ClusterControlService:
    def _get_latest_cluster(self, db, user_id: str) -> Dict[str, Any]:
        cluster = db.clusters.find_one(
            {"userId": user_id},
            sort=[("createdAt", -1)]
        )
        if not cluster:
            raise ValueError("Aucun cluster trouvé pour cet utilisateur.")
        return cluster

    def _get_cluster_by_id(self, db, user_id: str, cluster_id: str) -> Dict[str, Any]:
        cluster = db.clusters.find_one({
            "_id": ObjectId(cluster_id),
            "userId": user_id
        })
        if not cluster:
            raise ValueError("Cluster introuvable pour cet utilisateur.")
        return cluster

    def _get_target_cluster(self, db, user_id: str, cluster_id: Optional[str] = None) -> Dict[str, Any]:
        if cluster_id:
            return self._get_cluster_by_id(db, user_id, cluster_id)
        return self._get_latest_cluster(db, user_id)

    def _services_cfg(self, cluster: Dict[str, Any]) -> Dict[str, Any]:
        return cluster.get("services", {}) or {}

    def _platforms(self, cluster: Dict[str, Any]) -> Dict[str, bool]:
        return self._services_cfg(cluster).get("platforms", {}) or {}

    def _assignments(self, cluster: Dict[str, Any]) -> List[Dict[str, Any]]:
        return self._services_cfg(cluster).get("assignments", []) or []

    def _cluster_vm_names(self, cluster: Dict[str, Any]) -> List[str]:
        names: List[str] = []
        for item in self._assignments(cluster):
            vm_name = str(item.get("vmName") or "").strip()
            if vm_name and vm_name not in names:
                names.append(vm_name)
        return names

    def _master_vm_name(self, cluster: Dict[str, Any]) -> str:
        services = self._services_cfg(cluster)
        assignments = self._assignments(cluster)
        infrastructure = cluster.get("infrastructure", {}) or {}
        vms = infrastructure.get("vms", []) or []

        hadoop_mode = str(services.get("hadoopMode") or "standard").strip().lower()

        if hadoop_mode == "ha":
            for item in assignments:
                roles = [str(x).strip().lower() for x in (item.get("roles") or [])]
                if "active-namenode" in roles:
                    return str(item.get("vmName") or "").strip()

        for role_name in ["namenode", "spark-master", "resourcemanager"]:
            for item in assignments:
                roles = [str(x).strip().lower() for x in (item.get("roles") or [])]
                if role_name in roles:
                    return str(item.get("vmName") or "").strip()

        cluster_vm_names = self._cluster_vm_names(cluster)
        if cluster_vm_names:
            return cluster_vm_names[0]

        if vms:
            return str(vms[0].get("name") or "").strip()

        raise ValueError("Impossible d’identifier la VM master.")

    def _get_cluster_name(self, cluster: Dict[str, Any]) -> str:
        infrastructure = cluster.get("infrastructure", {}) or {}
        return str(
            cluster.get("name")
            or infrastructure.get("clusterName")
            or "bigdata-cluster"
        ).strip()

    def _get_ssh_data(self, cluster: Dict[str, Any]) -> Dict[str, Any]:
        ssh = cluster.get("ssh", {}) or {}
        if not ssh.get("ip") or not ssh.get("user") or not ssh.get("password"):
            raise ValueError("Les informations SSH du host distant sont incomplètes dans MongoDB.")
        return ssh

    def _get_runner_and_paths(self, cluster: Dict[str, Any]):
        ssh_data = self._get_ssh_data(cluster)
        runner = vagrant_service.build_runner(ssh_data)
        cluster_name = self._get_cluster_name(cluster)
        paths = runtime_check_service.build_cluster_paths(cluster_name)
        return runner, paths

    def _get_vm_configs(self, cluster: Dict[str, Any]):
        ssh_data = self._get_ssh_data(cluster)
        cluster_name = self._get_cluster_name(cluster)
        vm_configs = runtime_check_service.get_vm_configs(ssh_data, cluster_name)
        if not vm_configs:
            raise ValueError("Impossible de récupérer vagrant ssh-config pour ce cluster.")
        return vm_configs

    def _run_vagrant_for_vm(
        self,
        runner,
        base_dir: str,
        vm_name: str,
        action: str
    ):
        if action not in ["up", "halt", "reload", "status"]:
            raise ValueError("Action Vagrant non supportée.")

        script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant {action} {vm_name}"
vagrant {action} "{vm_name}"
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_EXIT_CODE=" + $exitCode)
exit $exitCode
"""
        return runner.run_powershell_encoded(script)

    def _run_vagrant_for_cluster_vms(
        self,
        runner,
        base_dir: str,
        vm_names: List[str],
        action: str
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []

        for vm_name in vm_names:
            out, err, code = self._run_vagrant_for_vm(runner, base_dir, vm_name, action)
            results.append({
                "step": f"vagrant {action} {vm_name}",
                "vmName": vm_name,
                "code": code,
                "stdout": out[-2000:],
                "stderr": err[-2000:],
                "status": "ok" if code == 0 else "error"
            })

        return results

    def start_cluster(self, db, user_id: str, cluster_id: Optional[str] = None) -> Dict[str, Any]:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        runner, paths = self._get_runner_and_paths(cluster)
        master_vm = self._master_vm_name(cluster)
        platforms = self._platforms(cluster)
        services_cfg = self._services_cfg(cluster)
        cluster_vm_names = self._cluster_vm_names(cluster)

        if not cluster_vm_names:
            raise ValueError("Aucune VM métier assignée trouvée pour ce cluster.")

        results: List[Dict[str, Any]] = []

        vagrant_results = self._run_vagrant_for_cluster_vms(
            runner=runner,
            base_dir=paths["baseDir"],
            vm_names=cluster_vm_names,
            action="up"
        )
        results.extend(vagrant_results)

        if any(item["code"] != 0 for item in vagrant_results):
            return {
                "clusterId": str(cluster.get("_id")),
                "clusterName": cluster.get("name"),
                "masterVm": master_vm,
                "clusterVmNames": cluster_vm_names,
                "actions": results
            }

        vm_configs = self._get_vm_configs(cluster)

        if platforms.get("hadoop"):
            out, err, code = runtime_check_service.run_vm_command(
                vm_configs,
                master_vm,
                "bash -lc 'start-dfs.sh || true'",
                timeout=180
            )
            results.append({
                "step": "start-dfs.sh",
                "vmName": master_vm,
                "code": code,
                "stdout": out[-2000:],
                "stderr": err[-2000:],
                "status": "ok" if code == 0 else "error"
            })

            out, err, code = runtime_check_service.run_vm_command(
                vm_configs,
                master_vm,
                "bash -lc 'start-yarn.sh || true'",
                timeout=180
            )
            results.append({
                "step": "start-yarn.sh",
                "vmName": master_vm,
                "code": code,
                "stdout": out[-2000:],
                "stderr": err[-2000:],
                "status": "ok" if code == 0 else "error"
            })

        if platforms.get("spark"):
            spark_mode = str(services_cfg.get("sparkMode") or "standalone").strip().lower()
            if spark_mode == "standalone":
                out, err, code = runtime_check_service.run_vm_command(
                    vm_configs,
                    master_vm,
                    "bash -lc '$SPARK_HOME/sbin/start-master.sh || true'",
                    timeout=120
                )
                results.append({
                    "step": "start-master.sh",
                    "vmName": master_vm,
                    "code": code,
                    "stdout": out[-2000:],
                    "stderr": err[-2000:],
                    "status": "ok" if code == 0 else "error"
                })

                out, err, code = runtime_check_service.run_vm_command(
                    vm_configs,
                    master_vm,
                    "bash -lc '$SPARK_HOME/sbin/start-workers.sh spark://$(hostname):7077 || true'",
                    timeout=120
                )
                results.append({
                    "step": "start-workers.sh",
                    "vmName": master_vm,
                    "code": code,
                    "stdout": out[-2000:],
                    "stderr": err[-2000:],
                    "status": "ok" if code == 0 else "error"
                })

        if platforms.get("kafka"):
            pass

        return {
            "clusterId": str(cluster.get("_id")),
            "clusterName": cluster.get("name"),
            "masterVm": master_vm,
            "clusterVmNames": cluster_vm_names,
            "actions": results
        }

    def stop_cluster(self, db, user_id: str, cluster_id: Optional[str] = None) -> Dict[str, Any]:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        runner, paths = self._get_runner_and_paths(cluster)
        master_vm = self._master_vm_name(cluster)
        platforms = self._platforms(cluster)
        services_cfg = self._services_cfg(cluster)
        cluster_vm_names = self._cluster_vm_names(cluster)

        if not cluster_vm_names:
            raise ValueError("Aucune VM métier assignée trouvée pour ce cluster.")

        results: List[Dict[str, Any]] = []
        vm_configs = []
        try:
            vm_configs = self._get_vm_configs(cluster)
        except Exception:
            vm_configs = []

        if platforms.get("spark") and vm_configs:
            spark_mode = str(services_cfg.get("sparkMode") or "standalone").strip().lower()
            if spark_mode == "standalone":
                out, err, code = runtime_check_service.run_vm_command(
                    vm_configs,
                    master_vm,
                    "bash -lc '$SPARK_HOME/sbin/stop-workers.sh || true'",
                    timeout=120
                )
                results.append({
                    "step": "stop-workers.sh",
                    "vmName": master_vm,
                    "code": code,
                    "stdout": out[-2000:],
                    "stderr": err[-2000:],
                    "status": "ok" if code == 0 else "error"
                })

                out, err, code = runtime_check_service.run_vm_command(
                    vm_configs,
                    master_vm,
                    "bash -lc '$SPARK_HOME/sbin/stop-master.sh || true'",
                    timeout=120
                )
                results.append({
                    "step": "stop-master.sh",
                    "vmName": master_vm,
                    "code": code,
                    "stdout": out[-2000:],
                    "stderr": err[-2000:],
                    "status": "ok" if code == 0 else "error"
                })

        if platforms.get("hadoop") and vm_configs:
            out, err, code = runtime_check_service.run_vm_command(
                vm_configs,
                master_vm,
                "bash -lc 'stop-yarn.sh || true'",
                timeout=180
            )
            results.append({
                "step": "stop-yarn.sh",
                "vmName": master_vm,
                "code": code,
                "stdout": out[-2000:],
                "stderr": err[-2000:],
                "status": "ok" if code == 0 else "error"
            })

            out, err, code = runtime_check_service.run_vm_command(
                vm_configs,
                master_vm,
                "bash -lc 'stop-dfs.sh || true'",
                timeout=180
            )
            results.append({
                "step": "stop-dfs.sh",
                "vmName": master_vm,
                "code": code,
                "stdout": out[-2000:],
                "stderr": err[-2000:],
                "status": "ok" if code == 0 else "error"
            })

        if platforms.get("kafka"):
            pass

        vagrant_results = self._run_vagrant_for_cluster_vms(
            runner=runner,
            base_dir=paths["baseDir"],
            vm_names=list(reversed(cluster_vm_names)),
            action="halt"
        )
        results.extend(vagrant_results)

        return {
            "clusterId": str(cluster.get("_id")),
            "clusterName": cluster.get("name"),
            "masterVm": master_vm,
            "clusterVmNames": cluster_vm_names,
            "actions": results
        }

    def restart_cluster(self, db, user_id: str, cluster_id: Optional[str] = None) -> Dict[str, Any]:
        stop_result = self.stop_cluster(db, user_id, cluster_id)
        start_result = self.start_cluster(db, user_id, cluster_id)

        return {
            "clusterId": start_result.get("clusterId"),
            "clusterName": start_result.get("clusterName"),
            "masterVm": start_result.get("masterVm"),
            "clusterVmNames": start_result.get("clusterVmNames", []),
            "stopActions": stop_result.get("actions", []),
            "startActions": start_result.get("actions", [])
        }


cluster_control_service = ClusterControlService()