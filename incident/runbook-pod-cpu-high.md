# Incident Runbook: K8sPodCPUHighUsage

## 1. Thông tin cảnh báo (Alert Information)

| Thuộc tính | Giá trị |
|---|---|
| Alert Rule | K8sPodCPUHighUsage |
| Folder | K8S Alerts |
| Evaluation Group | k8s-fast-eval |
| Severity | Warning |
| Cluster | openstack-onpremise |
| Namespace | jobportal |
| CPU Threshold | 0.08 cores (80m) |
| Evaluation Interval | 10s |
| Pending Period | 1m |
| Monitoring System | Prometheus và Grafana |
| Notification Channel | Email (SMTP) |

### PromQL Query

```promql
sum by (pod, namespace) (
  rate(container_cpu_usage_seconds_total{
    cluster="openstack-onpremise",
    namespace="jobportal",
    container!=""
  }[5m])
)
```

### Điều kiện kích hoạt

Cảnh báo được kích hoạt khi mức sử dụng CPU của Pod,
được tính trên cửa sổ thời gian 5 phút, vượt 0.08 cores
(80m) và duy trì điều kiện này liên tục trong 1 phút.

Ngưỡng 80m được thiết lập phục vụ môi trường thực nghiệm
Lab và có thể được điều chỉnh khi triển khai Production.

## 2. Phạm vi ảnh hưởng (Blast Radius)

### Thành phần cần kiểm tra

- Backend Deployment (Spring Boot).
- Frontend Deployment (ReactJS).
- Database StatefulSet (MySQL).
- NGINX Ingress Controller.
- Worker Node đang vận hành Pod phát sinh cảnh báo.

### Các ảnh hưởng có thể xảy ra

- Gia tăng thời gian phản hồi API.
- Suy giảm thông lượng xử lý yêu cầu.
- Gia tăng tỷ lệ HTTP Error và Timeout.
- CPU Throttling.
- Gia tăng thời gian chờ xử lý tại Backend.
- Suy giảm khả năng phục vụ người dùng.

Kiểm tra phạm vi ảnh hưởng thực tế trên từng Pod, Node
và các dịch vụ phụ thuộc trước khi đưa ra kết luận.

## 3. Quy trình tiếp nhận sự cố (Incident Detection)

Khi nhận được email cảnh báo từ Grafana, người vận hành
thực hiện các bước sau:

1. Xác nhận trạng thái cảnh báo Firing.
2. Ghi nhận thời điểm phát sinh cảnh báo.
3. Xác định Cluster, Namespace và Pod bị ảnh hưởng.
4. Kiểm tra giá trị CPU tại thời điểm cảnh báo.
5. Truy cập Incident Runbook từ liên kết trong email.
6. Xác định khoảng thời gian cần điều tra.
7. Kiểm tra mức độ ảnh hưởng đến người dùng.

Sử dụng cùng khoảng thời gian và múi giờ trên Grafana,
Kibana và Elastic APM để đối chiếu dữ liệu.

Nếu phiên kiểm thử đang gây suy giảm nghiêm trọng,
dừng tạo tải trước khi tiếp tục điều tra.

## 4. Kiểm tra trạng thái Kubernetes

### 4.1. Kiểm tra trạng thái Pod và Deployment

```bash
kubectl get deploy,pods -n jobportal -o wide
```

Kiểm tra:

- Trạng thái Running và Ready của Pod.
- Số lượng Pod Restart.
- Desired và Available Replicas.
- Worker Node đang vận hành Pod.
- Pending, CrashLoopBackOff hoặc OOMKilled.

### 4.2. Kiểm tra mức sử dụng tài nguyên

```bash
kubectl top pods -n jobportal
kubectl top nodes
```

Đối chiếu mức sử dụng CPU và RAM giữa các Pod,
đồng thời kiểm tra tài nguyên còn khả dụng của Worker Node.

### 4.3. Kiểm tra cấu hình tài nguyên của Pod

```bash
kubectl describe pod <pod-name> -n jobportal
```

Kiểm tra:

- CPU Requests và Limits.
- Memory Requests và Limits.
- Container State và Last State.
- Readiness Probe và Liveness Probe.
- Các sự kiện bất thường.

### 4.4. Kiểm tra Kubernetes Events

```bash
kubectl get events -n jobportal \
  --sort-by='.metadata.creationTimestamp' | tail -n 20
```

Xác định các sự kiện liên quan đến tài nguyên,
lập lịch Pod, khởi động lại container hoặc lỗi sức khỏe
của ứng dụng.

## 5. Phân tích nguyên nhân gốc (Root Cause Analysis)

Quy trình điều tra sử dụng ba nguồn dữ liệu quan sát
phân tán gồm Metrics, Logs và Traces.

### 5.1. Phân tích Metrics – Prometheus và Grafana

Truy cập Grafana Dashboard:

https://grafana.chausu.name.vn

Chọn Namespace `jobportal` và workload tương ứng
với Pod phát sinh cảnh báo.

#### Các chỉ số cần kiểm tra

| Metric | Mục đích |
|---|---|
| CPU Usage | Xác định mức tiêu thụ CPU |
| CPU Requests / Limits | Đối chiếu tài nguyên được cấu hình |
| CPU Throttling | Kiểm tra tình trạng CPU bị giới hạn |
| RAM Working Set | Kiểm tra áp lực bộ nhớ |
| API Traffic (RPS) | Xác định biến động lưu lượng |
| API Latency (p50/p95/p99) | Xác định mức độ suy giảm hiệu năng |
| HTTP 4xx/5xx | Phân tích tỷ lệ lỗi |
| Desired vs Available Replicas | Kiểm tra tính sẵn sàng |
| Pod Restart Count | Phát hiện container khởi động lại |

#### PromQL kiểm tra CPU Usage

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    cluster="openstack-onpremise",
    namespace="jobportal",
    container!=""
  }[5m])
)
```

#### PromQL kiểm tra Memory Working Set

```promql
sum by (pod) (
  container_memory_working_set_bytes{
    cluster="openstack-onpremise",
    namespace="jobportal",
    container!="",
    container!="POD"
  }
) / 1024 / 1024
```

Đơn vị: MiB.

#### PromQL kiểm tra CPU Throttling

```promql
100 *
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    cluster="openstack-onpremise",
    namespace="jobportal",
    container!="",
    container!="POD"
  }[5m])
)
/
sum by (pod) (
  rate(container_cpu_cfs_periods_total{
    cluster="openstack-onpremise",
    namespace="jobportal",
    container!="",
    container!="POD"
  }[5m])
)
```

Chỉ số thể hiện tỷ lệ chu kỳ CPU bị throttling.

Nếu Prometheus chưa thu thập các metric CFS,
ghi nhận việc thiếu dữ liệu và chưa kết luận về
tình trạng CPU Throttling.

#### Hướng phân tích

- CPU và RPS cùng tăng: kiểm tra tác động của lưu lượng.
- CPU tăng nhưng RPS thấp: kiểm tra tác vụ nội bộ,
  xử lý nghiệp vụ hoặc tiến trình bất thường.
- CPU Throttling tăng: kiểm tra giới hạn CPU của container.
- RAM tiến gần Memory Limit: kiểm tra áp lực bộ nhớ,
  Garbage Collection và OOMKilled.
- Latency tăng nhưng CPU thấp: kiểm tra thời gian chờ,
  Database, Connection Pool và các dịch vụ phụ thuộc.
- CPU giữa các Pod chênh lệch lớn: kiểm tra phân phối tải.

CPU vượt Request hoặc ngưỡng cảnh báo chưa đủ
để kết luận ứng dụng đã cạn tài nguyên CPU.

### 5.2. Phân tích Logs – Fluent Bit và Kibana

Truy cập Kibana Discover:

https://kibana.chausu.name.vn

Data View: `k8s-logs*`

#### Bước 1. Kiểm tra Access Logs của NGINX Ingress

```kql
kubernetes.namespace_name: "ingress-nginx"
and "/auth/login"
```

Kiểm tra các thông tin:

- Timestamp.
- HTTP Method.
- Request Path.
- HTTP Status Code.
- Request Time.
- Upstream Response Time.
- Upstream Address.
- Request ID.

#### Bước 2. Kiểm tra Logs của Backend

```kql
kubernetes.namespace_name: "jobportal"
and kubernetes.pod_name: jobportal-backend*
```

Lọc các nhật ký bất thường:

```kql
kubernetes.namespace_name: "jobportal"
and kubernetes.pod_name: jobportal-backend*
and ("ERROR" or "Exception" or "Timeout")
```

Có thể đối chiếu trực tiếp với Kubernetes:

```bash
kubectl logs <pod-name> -n jobportal --since=15m
```

#### Bước 3. Phân loại lỗi

| Mã lỗi | Hướng điều tra |
|---|---|
| HTTP 400 | Kiểm tra dữ liệu yêu cầu |
| HTTP 401 | Kiểm tra xác thực người dùng |
| HTTP 403 | Kiểm tra quyền truy cập |
| HTTP 499 | Kiểm tra client đóng kết nối và thời gian chờ |
| HTTP 500 | Kiểm tra Exception tại Backend |
| HTTP 502 | Kiểm tra kết nối tới Upstream |
| HTTP 503 | Kiểm tra khả năng phục vụ và Endpoint |
| HTTP 504 | Kiểm tra thời gian phản hồi của Upstream |
| Locust HTTP 0 | Kiểm tra Timeout, lỗi mạng và ngoại lệ client |

HTTP 499 cần được đối chiếu với thời gian xử lý
Backend, cấu hình timeout và nhật ký phía client.

Locust HTTP 0 không phải mã HTTP thực tế do
máy chủ trả về. Cần kiểm tra ngoại lệ gốc để xác định
nguyên nhân cụ thể.

### 5.3. Phân tích Traces – OpenTelemetry và Elastic APM

Truy cập:

Kibana → Observability → APM → Services
→ jobportal-backend → Transactions.

#### Bước 1. Xác định Transaction bất thường

- Chọn API có độ trễ cao.
- Kiểm tra Latency và Throughput.
- Kiểm tra Failed Transaction Rate nếu có.
- Chọn khoảng thời gian xảy ra sự cố.
- Lựa chọn Trace Sample có thời gian xử lý lớn.

#### Bước 2. Phân tích Trace Waterfall

| Thành phần | Nội dung kiểm tra |
|---|---|
| HTTP Transaction | Tổng thời gian xử lý Backend |
| Repository | Thời gian truy xuất dữ liệu |
| JDBC Span | Thời gian tương tác Database |
| SELECT / INSERT / UPDATE | Thời gian thực thi SQL |
| Transaction.commit | Thời gian hoàn tất giao dịch |
| External HTTP Call | Thời gian chờ dịch vụ bên ngoài |
| Khoảng trống giữa các Span | Xử lý chưa được ghi nhận chi tiết |

#### Bước 3. Khoanh vùng điểm nghẽn

- Nếu JDBC Span chiếm phần lớn thời gian giao dịch,
  kiểm tra truy vấn SQL, khóa dữ liệu và hiệu năng MySQL.

- Nếu thời gian Repository lớn nhưng SQL thực thi nhanh,
  kiểm tra Connection Pool, ORM và xử lý dữ liệu.

- Nếu HTTP Transaction kéo dài nhưng các Span Database
  có thời gian thấp, kiểm tra xử lý nghiệp vụ,
  Thread Pool, CPU Throttling, Garbage Collection
  và các thao tác chưa được instrument.

- Nếu Backend xử lý nhanh nhưng client phản hồi chậm,
  kiểm tra Ingress, Upstream và đường truyền mạng.

- Nếu không tìm thấy Trace tương ứng, kiểm tra khả năng
  lấy mẫu, trạng thái OpenTelemetry Collector và pipeline
  vận chuyển dữ liệu trước khi kết luận.

Không cộng dồn thời gian các Span lồng nhau.
Đối chiếu thời điểm bắt đầu, kết thúc và quan hệ
giữa Span cha và Span con.

#### Bước 4. Kiểm tra Transaction Metadata

- Trace ID.
- Transaction ID.
- HTTP Response Status Code.
- HTTP Request Method.
- Service Name.
- Kubernetes Pod Name nếu có.
- Transaction Duration.

Request ID và Trace ID là hai định danh khác nhau.
Chỉ liên kết trực tiếp khi hệ thống đã cấu hình ánh xạ
hoặc ghi nhận đồng thời hai định danh.

## 6. Tổng hợp và xác định nguyên nhân

| Dấu hiệu quan sát | Nguyên nhân cần kiểm chứng |
|---|---|
| CPU cao, RPS tăng mạnh | Áp lực xử lý do lưu lượng |
| CPU Throttling tăng | CPU Limit chưa đáp ứng nhu cầu |
| RAM gần giới hạn, OOMKilled | Thiếu bộ nhớ |
| JDBC Span kéo dài | Điểm nghẽn Database |
| SQL nhanh, Transaction chậm | Xử lý hoặc thời gian chờ tại Backend |
| HTTP 499 và client timeout | Client ngừng chờ phản hồi |
| HTTP 502/504 | Kết nối hoặc phản hồi Upstream |
| Replica không đủ | Sự cố Deployment hoặc Pod |

### Nguyên tắc xác định Root Cause

- Đối chiếu Metrics, Logs và Traces trong cùng
  khoảng thời gian.
- Phân biệt triệu chứng, tác nhân kích hoạt và
  nguyên nhân kỹ thuật gốc.
- Kiểm tra các thay đổi cấu hình và phiên bản ứng dụng.
- Ghi nhận bằng chứng hỗ trợ từng giả thuyết.
- Nếu chưa đủ dữ liệu, ghi nhận nguyên nhân nghi vấn
  và đề xuất kiểm tra bổ sung.

## 7. Quy trình xử lý và phục hồi (Recovery)

### 7.1. Trường hợp tải phát sinh từ Locust

- Dừng phiên kiểm thử tải.
- Lưu kết quả Statistics, Charts và Failures.
- Ghi nhận thời điểm dừng tải.
- Theo dõi CPU, RAM và API Latency trên Grafana.
- Kiểm tra khả năng phản hồi của ứng dụng.

### 7.2. Trường hợp thiếu tài nguyên Backend

- Kiểm tra tài nguyên còn khả dụng trên Worker Node.
- Xác minh nhu cầu CPU và Memory thực tế.
- Đánh giá khả năng tăng số lượng Backend Replica.
- Điều chỉnh Requests và Limits khi có đủ bằng chứng.
- Quản lý thay đổi thông qua GitOps và ArgoCD.

### 7.3. Trường hợp điểm nghẽn Database

- Kiểm tra Slow Query và thời gian sử dụng kết nối.
- Kiểm tra Connection Pool.
- Kiểm tra tình trạng khóa dữ liệu.
- Đánh giá khả năng tối ưu truy vấn và Index.

### 7.4. Trường hợp lỗi ứng dụng hoặc phiên bản triển khai

- Kiểm tra lịch sử triển khai ứng dụng.
- Đối chiếu thời điểm phát sinh lỗi với thay đổi gần nhất.
- Hoàn nguyên phiên bản hoặc cấu hình thông qua GitOps
  nếu xác nhận thay đổi là nguyên nhân gây sự cố.
- Kiểm tra trạng thái Synced và Healthy trên ArgoCD.

Không khởi động lại toàn bộ Cluster hoặc Deployment
chỉ dựa trên cảnh báo CPU cao.

Mọi thay đổi tài nguyên và cấu hình phải được đánh giá
về phạm vi ảnh hưởng và khả năng hoàn tác.

## 8. Xác minh phục hồi (Recovery Verification)

### 8.1. Kiểm tra Kubernetes

```bash
kubectl get deploy,pods -n jobportal -o wide
kubectl top pods -n jobportal
kubectl top nodes
```

```bash
kubectl rollout status deployment/jobportal-backend-deployment \
  -n jobportal
```

### 8.2. Kiểm tra Grafana

- CPU giảm xuống dưới ngưỡng cảnh báo và trở về mức nền.
- RAM ổn định.
- Desired Replicas bằng Available Replicas.
- Không phát sinh Pod Restart bất thường.
- Không còn tình trạng gia tăng lỗi HTTP.
- Alert chuyển từ Firing về Normal.
- Kiểm tra email Resolved nếu đã cấu hình.

### 8.3. Kiểm tra khả năng phục vụ

- Thực hiện lại thao tác nghiệp vụ hợp lệ ở mức tải thấp.
- Xác nhận API trả về kết quả mong đợi.
- So sánh Response Time và Error Rate với Baseline.
- Kiểm tra Access Logs trên Kibana.
- Xác nhận thời gian xử lý Transaction trên Elastic APM.

Chỉ kết thúc sự cố sau khi xác minh tài nguyên,
trạng thái cảnh báo và khả năng phục vụ của ứng dụng
đã ổn định.

## 9. Ghi nhận sự cố (Incident Record)

| Thông tin | Kết quả |
|---|---|
| Incident ID | |
| Người phụ trách | |
| Thời điểm bắt đầu bất thường (T0) | |
| Thời điểm Alert Firing (T1) | |
| Thời điểm tiếp nhận cảnh báo (T2) | |
| Thời điểm xác định nguyên nhân (T3) | |
| Thời điểm phục hồi dịch vụ (T4) | |
| Pod bị ảnh hưởng | |
| API bị ảnh hưởng | |
| CPU Usage cao nhất | |
| Memory Usage cao nhất | |
| API Latency | |
| Error Rate | |
| Root Cause | |
| Mức độ xác nhận nguyên nhân | |
| Biện pháp xử lý | |
| Kết quả phục hồi | |
| Đề xuất phòng ngừa | |

### Chỉ số đánh giá thời gian xử lý

- Time to Detect (TTD): T1 - T0.
- Time to Acknowledge (TTA): T2 - T1.
- Investigation Time: T3 - T2.
- Time to Recover (TTR): T4 - T0.

Chỉ tính giá trị trung bình MTTD, MTTA và MTTR
khi có nhiều sự cố hoặc nhiều lần thực nghiệm
với cùng phương pháp đo.

## 10. Tài liệu và công cụ liên quan

| Thành phần | Liên kết |
|---|---|
| Grafana | https://grafana.chausu.name.vn |
| Kibana | https://kibana.chausu.name.vn |
| GitOps Repository | https://github.com/ChauSu36/hybrid-cloud-k8s-manifests |
| Alert Rules | [Grafana Alert Rules](../google-cloud/monitoring/grafana-provisioning/alerting/alert-rules.yaml) |
| Backend Deployment | [Backend Manifest](../openstack-onpremise/Backend/deployment.yaml) |
| Replica Mismatch Runbook | [Replica Mismatch](./runbook-replica-mismatch.md) |
