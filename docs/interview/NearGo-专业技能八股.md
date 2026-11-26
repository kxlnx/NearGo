# 专业技能 · 面试八股

> 按简历五条技能整理：**Java 基础、并发编程、数据库、Redis、消息队列**。
> 每题先给标准答法（面试可直接背），每组末尾的「落到 NearGo」负责把话题拉回项目——面试官追问时优先讲项目里的取舍，而不是继续背概念。

## 一、Java 基础

### 1. HashMap 的底层结构？JDK 8 改了什么？

- 数组 + 链表 + 红黑树；默认容量 16、负载因子 0.75，阈值 = 容量 × 0.75。
- 哈希扰动 `h ^ (h >>> 16)`，让高位参与下标计算；下标 `(n-1) & hash`，容量取 2 的幂。
- 冲突先挂链表；链表长度 ≥ 8 且数组长度 ≥ 64 才树化，否则先扩容；扩容 2 倍，JDK 8 用高低位拆分，不必重算 hash。
- JDK 7 头插（并发扩容可能成环），JDK 8 改尾插；HashMap 非线程安全，并发用 ConcurrentHashMap。

### 2. ArrayList 和 LinkedList 怎么选？

- ArrayList 是动态数组：随机访问 O(1)，尾部追加均摊 O(1)，中间插入/删除要搬元素 O(n)。
- LinkedList 是双向链表：头尾插入 O(1)，随机访问 O(n)，每个节点额外存前后指针，内存开销大、缓存不友好。
- 绝大多数场景选 ArrayList；只有频繁头尾增删、几乎不随机访问时才考虑 LinkedList（实际也常被 ArrayDeque 替代）。

### 3. JVM 运行时内存怎么划分？

- 线程私有：程序计数器、虚拟机栈（栈帧：局部变量表 / 操作数栈 / 动态链接 / 返回地址）、本地方法栈。
- 线程共享：堆（对象实例，分新生代 Eden/S0/S1 与老年代）、方法区（JDK 8 起为元空间，存类元信息、常量、静态变量）。
- 直接内存：NIO 的 DirectByteBuffer，不受堆大小限制，但受物理内存限制。
- 常见异常：StackOverflowError、`OutOfMemoryError: Java heap space`、元空间溢出。

### 4. 怎么判断对象可以回收？有哪些 GC 算法？

- 可达性分析：从 GC Roots（栈帧局部变量、静态变量、常量、JNI 引用等）出发，不可达即可回收；不用引用计数（解决不了循环引用）。
- 标记-清除：简单，但产生内存碎片。
- 复制：新生代用，Eden → Survivor，空间换效率。
- 标记-整理：老年代用，标记后压缩，无碎片但移动对象成本高。
- 分代收集：新生代复制、老年代标记-整理/清除，按对象存活时间分而治之。

### 5. 常见垃圾收集器？CMS 和 G1 有什么区别？

**先按分代 / 线程 / 算法分类**

- Serial：单线程，新生代复制，STW；Client 模式/小堆。
- ParNew：Serial 的多线程版，新生代；常与 CMS 搭配。
- Parallel Scavenge / Parallel Old：多线程，吞吐优先；JDK 8 默认。
- CMS：老年代并发标记清除，低延迟；JDK 9 废弃、JDK 14 移除。
- G1：Region 化，可预测停顿；JDK 9 起默认。
- ZGC / Shenandoah：超低停顿，适合超大堆。

**CMS 的四个阶段**

- 初始标记（STW）：只标记 GC Roots 直接关联的对象，很快。
- 并发标记：与用户线程并发，三色标记遍历对象图。
- 重新标记（STW）：修正并发期间引用变化（增量更新），比初始标记长。
- 并发清除：清理死亡对象，**不整理**。
- 缺点：CPU 敏感（默认占用 `(CPU+3)/4`）、浮动垃圾（要预留空间，`CMSInitiatingOccupancyFraction`）、**Concurrent Mode Failure**（老年代不够 → 退化 Serial Old 单线程 Full GC）、碎片（标记-清除不压缩，可能 promotion failed）。
- 参数：`-XX:+UseConcMarkSweepGC`、`-XX:CMSInitiatingOccupancyFraction`。

**G1 的关键设计**

- 堆分成大小相等的 Region（1–32MB，约 2048 个），逻辑分代（Eden/Survivor/Old），物理不连续。
- Humongous：大于 Region 50% 的对象放连续 Region，分配失败会触发 Full GC。
- Young GC：回收 Eden/Survivor Region，STW，复制到新 Survivor。
- Mixed GC：回收年轻代 + 部分老年代 Region（按回收价值），由 IHOP（默认 45%）触发并发标记。
- 四个阶段：初始标记（STW）→ 并发标记 → 最终标记（STW）→ 筛选回收（STW，按 `MaxGCPauseMillis` 选 Region 复制）。
- RSet（Remembered Set）+ Card Table：记录跨 Region 引用，避免全堆扫描；写屏障维护。
- SATB（Snapshot-At-The-Beginning）：并发标记按“开始时的快照”标记，写前屏障记录被删除的引用，宁可多留浮动垃圾也不漏标。
- 退化：并发模式失败/分配失败 → Full GC（JDK 10 前单线程，JEP 307 后并行），应尽量避免。

**CMS vs G1 主要区别**

| 维度 | CMS | G1 |
| --- | --- | --- |
| 内存布局 | 连续分代（新生代/老年代） | Region 化，逻辑分代、物理不连续 |
| 回收算法 | 标记-清除（不整理） | 标记-复制/整理（Region 间复制） |
| 碎片 | 有，可能 promotion failed | 基本无（复制），Humongous 例外 |
| 并发标记 | 增量更新（Incremental Update） | SATB（原始快照） |
| 重新标记阶段 | 处理并发期间**新增**的引用 | 处理并发期间**删除**的引用（SATB 队列） |
| 停顿 | 不可预测，取决于堆大小/对象 | 可预测，`-XX:MaxGCPauseMillis` |
| 大堆 | 标记慢、易 Concurrent Mode Failure | 适合 6GB+ 大堆 |
| 跨代引用 | 卡表 | RSet + 卡表 |
| Full GC | 退化 Serial Old 单线程 | 退化 Full GC（JDK 10+ 并行） |
| 版本 | JDK 14 移除 | JDK 9 默认 |

**再深一层：三色标记与漏标**

- 三色：黑（自身和成员都扫完）、灰（自身扫完、成员待扫）、白（未扫）。
- 漏标条件：黑对象**新增**了指向白对象的引用，同时灰对象到该白对象的引用被**删除**。
- CMS 增量更新：写屏障记录“黑 → 白”的新引用，重新标记时以这些引用为根重扫。
- G1 SATB：写前屏障把“将要删除的引用”记进队列，按并发开始时的快照标记；可能多留浮动垃圾，但不会漏标。

**一句话**

- CMS 追求低停顿，但碎片和 Concurrent Mode Failure 是硬伤；
- G1 用 Region + 复制 + 可预测停顿模型，把“停顿”变成可调参数，适合大堆；
- 核心区别记四个：**内存布局、回收算法、并发标记算法（增量更新 vs SATB）、停顿模型**。

### 6. 双亲委派是什么？为什么需要？

- 类加载请求先交给父加载器，父加载器加载不了再自己加载；层次：Bootstrap → Extension/Platform → Application → 自定义。
- 好处：避免核心类被篡改（自己写的 `java.lang.String` 不会被加载）、避免重复加载。
- 打破场景：SPI（线程上下文类加载器）、Tomcat 的 WebAppClassLoader（应用优先）、OSGi 模块化。

> **落到 NearGo**：项目里大量用 `HashMap` / `ArrayList` 承载上下文与查询结果；并发容器主要用 `ConcurrentHashMap`（Caffeine 内部）和 Redisson 的并发结构，没有自己造轮子。

## 二、并发编程

### 1. 创建线程有几种方式？

- 继承 Thread、实现 Runnable、实现 Callable + FutureTask（有返回值、可抛异常）、线程池（生产唯一推荐）。
- 本质都是 `new Thread(...).start()`；线程池复用线程，避免频繁创建销毁。
- 注意：`run()` 是普通方法调用，`start()` 才真正启动线程；Callable 的异常包在 `Future.get()` 的 ExecutionException 里。

### 2. 线程池的核心参数和执行流程？

- 7 个参数：`corePoolSize`、`maximumPoolSize`、`keepAliveTime`、`unit`、`workQueue`、`threadFactory`、`handler`。
- 流程：核心线程未满 → 建核心线程；核心满 → 入队列；队列满 → 建非核心线程到 max；再满 → 拒绝策略。
- 拒绝策略：AbortPolicy（默认抛异常）、CallerRunsPolicy（调用线程执行）、DiscardPolicy、DiscardOldestPolicy。
- 为什么不用 Executors：`newFixedThreadPool` 用无界队列可能 OOM，`newCachedThreadPool` 最大线程数是 `Integer.MAX_VALUE` 可能创建过多线程；应手动 `new ThreadPoolExecutor` 并指定有界队列。
- 参数怎么定：CPU 密集 ≈ 核数 + 1；IO 密集 ≈ 核数 × (1 + 等待时间/计算时间)，再结合压测调。

### 3. synchronized 的原理？和 ReentrantLock 区别？

**三种用法与锁对象**

- 实例方法：锁 `this`；静态方法：锁 `Class` 对象；代码块：锁括号里的对象。
- 锁的是**对象**，不是代码；同一个类的两个实例互不影响（实例方法）。

**字节码层面**

- 同步块：`monitorenter` / `monitorexit`，编译器保证异常路径也有 `monitorexit`（异常表）。
- 同步方法：方法访问标志 `ACC_SYNCHRONIZED`，JVM 隐式加锁。

**对象头与 Monitor**

- 对象头 Mark Word 存：hashCode、GC 年龄、锁标志位、偏向线程 ID、偏向时间戳、指向 Monitor 的指针。
- 重量级锁对应 `ObjectMonitor`：`_owner`、`_entryList`（阻塞等待）、`_waitSet`（wait）、`_recursions`（重入次数）。
- `wait/notify` 操作 Monitor 的等待集合；`sleep` 不释放锁，`wait` 释放锁。

**锁升级（JDK 6+）**

- 无锁 → 偏向锁：第一个线程 CAS 把 ID 写进 Mark Word，之后同一线程进入只比较 ID、不再 CAS；有竞争时撤销偏向。
- 轻量级锁：竞争时线程在栈帧建 Lock Record，CAS 把 Mark Word 指向它；失败自旋，自旋失败膨胀。
- 重量级锁：向 OS 申请 mutex，线程挂起/唤醒，开销大但适合长时间竞争。
- 注意：偏向锁在 JDK 15 起默认禁用/废弃（JEP 374），“JDK 6 引入、后续版本逐步废弃”即可。

**两个优化**

- 锁消除：逃逸分析发现对象不逃逸，去掉同步。
- 锁粗化：相邻同步块合并，减少加解锁次数。

**与 ReentrantLock 对比**

| 维度 | synchronized | ReentrantLock |
| --- | --- | --- |
| 实现 | JVM 字节码 / Monitor | JDK 层 AQS |
| 释放 | 自动（异常也释放） | 必须 `finally unlock` |
| 公平 | 非公平 | 可选公平/非公平 |
| 可中断 | 不支持 | `lockInterruptibly` |
| 超时 / tryLock | 不支持 | 支持 |
| 条件队列 | `wait/notify` 一个 | 多个 `Condition` |
| 性能 | JDK 6 后优化好 | 高竞争/复杂场景更灵活 |

- 选择：简单同步用 synchronized；需要公平、可中断、超时、多条件用 ReentrantLock；读多写少用 ReentrantReadWriteLock；计数用 LongAdder。

### 4. volatile 能保证什么？不能保证什么？

**三个语义**

- 可见性：一个线程写，其他线程立刻能看到。
- 有序性：禁止指令重排（内存屏障）。
- 不保证原子性：`i++`、`i += 1` 仍是读-改-写三步。

**可见性怎么实现**

- 写：插入 `StoreStore` + `StoreLoad` 屏障，把工作内存刷回主存，并让其他 CPU 缓存行失效（MESI）。
- 读：插入 `LoadLoad` / `LoadStore` 屏障，强制从主存/最新值读。

**有序性怎么实现**

- 四种屏障：`LoadLoad`、`StoreStore`、`LoadStore`、`StoreLoad`（最重）。
- volatile 写前 `StoreStore`、写后 `StoreLoad`；读后 `LoadLoad` / `LoadStore`。
- 典型：DCL 单例 `instance = new Singleton()` 三步（分配内存 → 初始化 → 赋值引用），不加 volatile 可能先赋值再初始化，别的线程拿到半成品。

**不保证原子性的例子**

- `volatile int count; count++` 多线程仍丢更新；用 `AtomicInteger` 或 `synchronized`。
- 适合“一写多读”的状态标志：`volatile boolean running`。

**其他**

- volatile 数组/对象引用只保证**引用**可见，不保证元素/字段；要元素可见得用 `AtomicReferenceArray` 或加锁。
- 与 synchronized 区别：volatile 轻量、不阻塞、不保证原子；synchronized 三者都保证但互斥。

### 5. CAS 是什么？ABA 问题怎么解决？

**原理**

- CAS(V, E, N)：内存值 V、期望 E、新值 N；V == E 才更新为 N，否则失败。
- 底层是 CPU `cmpxchg` 指令，Java 通过 `Unsafe.compareAndSwapInt` 等暴露。
- 原子类（AtomicInteger）、AQS、ConcurrentHashMap、LongAdder 都基于 CAS。

**自旋**

- 失败一般循环重试（自旋），直到成功；高竞争时空转耗 CPU。
- 可以加退让/限制自旋次数；JDK 原子类内部就是 `for` 循环。

**三个问题**

1. **ABA**：A→B→A，CAS 以为没变；解决：版本号 `AtomicStampedReference`、标记 `AtomicMarkableReference`。
2. **只能保证一个变量**：多变量用 `AtomicReference` 封装，或加锁。
3. **自旋开销**：高竞争下不如锁；用 LongAdder 分散热点。

**ABA 的真实危害**

- 无锁栈：线程 1 读栈顶 A（next = B），线程 2 把 A、B 弹出再压回 A，线程 1 CAS 成功但 B 已被弹出，栈结构错乱。
- 大多数计数场景 ABA 无影响，涉及引用/结构复用才要防。

**LongAdder vs AtomicLong**

- AtomicLong 所有线程 CAS 同一个 value，高竞争失败率高。
- LongAdder 分段（Cell 数组），不同线程分散累加，最后 `sum()`；高并发计数更快，但 `sum` 不是强一致快照。

### 6. AQS 的原理？

**核心组成**

- `volatile int state`：同步状态，语义由子类定义。
- CLH 双向队列：`head` / `tail`，Node 存线程、`waitStatus`、前后指针。
- 独占/共享两种模式；`exclusiveOwnerThread` 记录独占线程。

**获取与释放（独占）**

- `acquire`：先 `tryAcquire`，失败 `addWaiter` 入队，`acquireQueued` 自旋 / `park`；前驱是 head 且 `tryAcquire` 成功才出队。
- `release`：`tryRelease` 成功 → `unpark` 后继；后继被唤醒后重新竞争。
- 中断：`acquireInterruptibly` 检查中断；`cancelAcquire` 处理取消节点。

**模板方法**

- 子类实现 `tryAcquire` / `tryRelease` / `tryAcquireShared` / `tryReleaseShared` / `isHeldExclusively`。
- AQS 负责排队、阻塞、唤醒、状态管理，是“模板方法 + 状态机”。

**state 的语义**

- ReentrantLock：重入次数，0 未锁。
- Semaphore：剩余许可数。
- CountDownLatch：剩余计数，到 0 唤醒所有。
- ReentrantReadWriteLock：高 16 位读状态、低 16 位写状态。

**公平 / 非公平**

- 公平：`hasQueuedPredecessors()` 有前驱就排队。
- 非公平：直接 CAS 抢，抢不到再排队；吞吐高，可能饥饿。

**Condition**

- `ConditionObject` 实现 `Condition`，每个 Condition 一个等待队列；`await` 释放锁入等待队列，`signal` 移到同步队列。
- 一个 Lock 可以有多个 Condition（生产者/消费者分开）。

**追问**

- 为什么用双向队列？需要前驱唤醒后继、取消节点要断开前后指针。
- `waitStatus`：0 初始、-1 SIGNAL 需要唤醒后继、1 CANCELLED、-2 CONDITION、-3 PROPAGATE。
- AQS 和 synchronized 区别：Java 层、可中断/超时/公平/多条件。

### 7. ThreadLocal 为什么会内存泄漏？

**结构**

- 每个 Thread 有 `ThreadLocalMap`（ThreadLocal 的静态内部类），Entry 的 key 是 ThreadLocal 弱引用，value 强引用。
- 线程隔离：不同线程各自一份，天然无并发问题。

**泄漏原因**

- ThreadLocal 对象被回收 → key 变 null，但 Entry 仍被 Thread → map → Entry → value 强引用。
- 线程池线程长期存活，value 一直不释放；key 为 null 的 Entry 就是“stale entry”。
- `get/set/remove` 会顺带清理部分 stale entry，但不保证全清。

**正确用法**

- `try { ... } finally { threadLocal.remove(); }`。
- 声明 `static final` 让 key 生命周期与类一致，减少 key 被回收（但不能代替 remove）。
- 线程池场景必须 remove，否则下一个任务可能读到上一个任务的值（串号）。

**扩展**

- `InheritableThreadLocal`：创建子线程时复制父线程值；线程池复用线程时失效。
- `TransmittableThreadLocal`（阿里 TTL）：解决线程池父子传递。
- 场景：用户上下文、traceId、SimpleDateFormat（线程不安全）。

> **落到 NearGo**：秒杀消费端用 Redisson 的 `RLock`（**Redis 实现的分布式锁，不是 AQS**）按 userId 串行化；登录用户放 `UserHolder`（ThreadLocal），`RefreshTokenInterceptor#afterCompletion` 里 `removeUser()`，避免线程池串号；缓存重建用固定 10 线程的线程池（无界队列，高峰有堆积风险）；对账引擎的 `visited` 是方法局部变量，靠栈封闭保证线程安全。

## 三、数据库

### 1. 事务的 ACID 怎么实现？

- 原子性：undo log，回滚时反向执行。
- 持久性：redo log（WAL），先写日志再刷脏页；崩溃恢复重放。
- 隔离性：锁 + MVCC（ReadView + undo 版本链）。
- 一致性：数据库约束 + 应用层业务规则，是最终目的，靠前三个保证。

### 2. 隔离级别有哪些？MySQL 默认哪个？

- 读未提交（脏读）、读已提交（不可重复读）、可重复读（幻读）、串行化。
- MySQL 默认 RR（可重复读）；RR 下快照读靠 MVCC，当前读靠间隙锁/临键锁，基本解决幻读。
- 幻读：同一事务两次范围查询结果集不同；RR 用 Next-Key Lock（记录锁 + 间隙锁）堵插入。
- 隔离级别越低并发越高、问题越多；互联网常用 RC + 应用层兜底。

### 3. 为什么用 B+ 树做索引？

- B+ 树矮胖：非叶子只存键、不存数据，一页能放更多键，树高更低，磁盘 IO 少。
- 叶子节点存数据（聚簇索引存整行，二级索引存主键）并用链表相连，范围查询/排序友好。
- 对比：B 树非叶子也存数据，范围查询要中序遍历；Hash 只支持等值，不支持范围和排序。
- 回表：二级索引查到主键，再回聚簇索引取整行；覆盖索引（查询列都在索引里）可以避免回表。

### 4. 索引什么时候会失效？

- 列上做函数/运算、隐式类型转换（字符串列传数字）。
- 前导模糊 `like '%xx'`；OR 条件有一边没索引。
- 联合索引不满足最左前缀；范围条件之后的列用不上。
- 区分度太低（如性别）、`!=` / `not in` 可能全表扫、优化器估算走全表更快。
- 用 `explain` 看 type/key/rows/Extra 验证，不要凭感觉。

### 5. SQL 调优怎么做？

- 开慢查询日志，定位具体 SQL；`explain` 看执行计划：type（ref/range/ALL）、key、rows、Extra（Using index / filesort / temporary）。
- 建合适的联合索引，遵守最左前缀；尽量覆盖索引，避免 `select *`。
- 深分页优化：延迟关联（先查主键再 join）或游标（`where id > lastId`）。
- 小表驱动大表、批量插入/更新、减少事务粒度；必要时读写分离、加缓存。

### 6. 什么时候分库分表？有哪些坑？

- 先做索引、SQL 优化、缓存、读写分离；单表千万级或单库容量/QPS 到瓶颈再考虑。
- 垂直拆分：按业务拆库、按字段拆表；水平拆分：按分片键（用户 ID/订单 ID）取模或范围。
- 坑：跨库 join、分布式事务、全局唯一 ID（雪花/号段）、跨分片分页/聚合、扩容（一致性哈希/双倍扩容）、热点分片。
- 分片键要选分布均匀且查询必带的字段，否则大量跨片查询。

### 7. InnoDB 的锁有哪些？死锁怎么排查？

- 行锁（Record Lock）、间隙锁（Gap Lock）、临键锁（Next-Key Lock，RR 默认）、表锁/意向锁。
- 快照读不加锁（MVCC），当前读（`for update` / `update` / `delete`）加临键锁。
- 死锁：两个事务以相反顺序加锁；`show engine innodb status` 看 LATEST DETECTED DEADLOCK；按固定顺序访问、缩短事务、降低隔离级别。
- 间隙锁在 RR 下才有，RC 下基本只有记录锁，并发更高但幻读要靠应用兜。

> **落到 NearGo**：秒杀扣库存用 `update ... where stock > 0` 的条件更新（CAS 思路）防超卖；订单状态用 `where status = 1` 条件更新解决支付/关单竞争；项目没有分库分表——单表数据量没到，简历里写的是“了解”，别答成“做过”。

## 四、Redis

### 1. 常用数据结构及底层？

- String：SDS（记录长度、二进制安全、预分配），用于缓存、计数器、分布式锁。
- List：quicklist（双向链表 + listpack），用于队列/栈。
- Hash：listpack 或 hashtable，用于对象字段（如 reservation 流水）。
- Set：intset 或 listpack/hashtable，用于去重、共同好友（SINTER）。
- ZSet：listpack 或 skiplist + dict，用于排行榜、延迟队列。
- 扩展：Bitmap（签到）、HyperLogLog（UV 估算）、GEO（附近的人）、Stream（消息流）。

### 2. RDB 和 AOF 怎么选？

- RDB：某一时刻快照，`bgsave` fork 子进程 + COW；文件小、恢复快，但可能丢最后一次快照后的数据。
- AOF：追加写命令；`appendfsync` 三档（always/everysec/no），everysec 最多丢 1 秒；文件大、恢复慢，有重写机制。
- 混合持久化（4.0+）：AOF 重写时前半段 RDB 格式、后半段增量命令，兼顾恢复速度和丢数据。
- 生产建议：两者都开或混合持久化；纯缓存场景可只开 RDB。

### 3. 内存淘汰策略有哪些？

- `maxmemory` 设置上限；8 种策略：noeviction、allkeys-lru/lfu/random、volatile-lru/lfu/random/ttl。
- LRU 是近似 LRU（采样），LFU 按访问频率（4.0+），volatile-* 只淘汰设置了过期时间的 key。
- 默认 noeviction：写满直接报错；纯缓存建议 allkeys-lru，混合存储建议 volatile-lru。
- 淘汰不是清理过期 key 的唯一方式：惰性删除 + 定期删除也在清理过期 key。

### 4. 缓存穿透、击穿、雪崩分别是什么？怎么解？

- 穿透：查不存在的数据，请求都打到 DB；解：空值缓存（短 TTL）、布隆过滤器、参数校验。
- 击穿：热点 key 过期瞬间大量并发回源；解：互斥锁重建（只有一个线程回源）、逻辑过期（返回旧值 + 异步重建）、热点 key 永不过期。
- 雪崩：大量 key 同时过期或 Redis 宕机；解：TTL 加随机值、集群/主从、限流降级、多级缓存（本地 Caffeine）。
- 三者区别：穿透是“数据不存在”，击穿是“单个热点失效”，雪崩是“大面积失效/故障”。

### 5. 缓存和数据库怎么保持一致？

- 常用 Cache Aside：读时先读缓存、未命中查库回填；写时先更新数据库、再删除缓存。
- 为什么删缓存而不是更新缓存：并发写更新缓存可能乱序；删除更简单，下次读再回填。
- 仍有窗口：删缓存失败/主从延迟；可延迟双删、订阅 binlog（Canal）异步删、最终一致 + TTL 兜底。
- 强一致不能只靠缓存，核心数据以 DB 为准，缓存允许短暂旧值。

### 6. Redis 为什么快？单线程还是多线程？

- 纯内存操作；单线程避免锁竞争和上下文切换；IO 多路复用（epoll）处理大量连接；数据结构高效。
- 6.0 起网络 IO 多线程（读请求/写响应），命令执行仍是单线程，所以不用考虑命令级并发。
- 慢的原因通常是大 key、复杂命令（keys、hgetall 大 hash）、集中过期、网络/CPU 饱和。

### 7. Redis 分布式锁怎么实现？

- `SET key value NX PX 30000` 加锁，value 用唯一标识（UUID/线程 ID）。
- 解锁必须 Lua 比对 value 再删除，防止误删别人的锁。
- 锁过期但业务没跑完：Redisson 看门狗自动续期；可重入用 Hash 记录重入次数。
- RedLock 在时钟漂移/网络分区下有争议，强一致场景更建议 ZooKeeper/etcd 或数据库锁。

> **落到 NearGo**：秒杀用 Lua 原子完成“查库存 + 去重 + 扣减 + 写预扣流水”；缓存用逻辑过期 + 重建令牌（互斥锁只锁重建）；空值缓存 2 秒防穿透；优惠券详情用 Caffeine + Redis 两级缓存，库存不进缓存、实时读 `seckill:stock`。

## 五、消息队列

### 1. 为什么要用 MQ？

- 解耦：生产者只发消息，不关心谁消费。
- 削峰：突发流量先入队，消费端按能力拉取。
- 异步：非核心链路（通知、积分）异步化，缩短响应时间。
- 代价：系统复杂度上升、一致性问题、重复消费、消息堆积、顺序问题。

### 2. Kafka 和 RocketMQ 怎么选？

- Kafka：吞吐极高，适合日志/大数据/流处理；分区顺序、生态好；延迟消息、事务消息能力弱。
- RocketMQ：阿里开源，低延迟，事务消息、延迟消息、死信队列、消息重试、顺序消息齐全；电商/金融场景多。
- 选型看场景：日志采集选 Kafka；业务消息（订单、支付、延迟关单）选 RocketMQ。
- 本项目选 RocketMQ：需要同步发送确认、延迟关单、消费失败重试和死信兜底。

### 3. Topic、Partition、Offset、消费者组是什么关系？

- Topic：逻辑分类；一个 Topic 分多个 Partition/Queue。
- Partition：并行和顺序的基本单位；同一分区内有序，分区之间无序。
- Offset：消费者在分区内的消费位点，提交后表示“已消费到哪”。
- 消费者组：组内一个分区只分给一个消费者（并行），组间互不影响。
- 重平衡：消费者增减/分区变化触发，期间可能重复消费，所以消费要幂等。

### 4. 消息确认和重试机制？

**生产端确认**

- Kafka `acks`：`0`（发出即成功，可能丢）、`1`（leader 写入即成功，leader 挂可能丢）、`all/-1`（ISR 全部同步成功，最安全）；配合 `retries`、`delivery.timeout.ms`。
- Kafka 幂等生产者：`enable.idempotence=true`，Broker 用 PID + sequence 去重，解决“重试导致的重复”。
- RocketMQ `syncSend` 返回 `SendResult`，`sendStatus` 有 `SEND_OK` / `FLUSH_DISK_TIMEOUT` / `FLUSH_SLAVE_TIMEOUT` / `SLAVE_NOT_AVAILABLE`；只有 `SEND_OK` 才算确认。
- 同步发送失败默认重试 2 次（`retryTimesWhenSendFailed`），异步发送默认不重试；`oneway` 不等结果，可能丢。
- 生产重试会带来重复消息，所以消费端必须幂等。

**消费端确认**

- Kafka 自动提交 `enable.auto.commit=true`：可能“先提交后处理”丢消息，也可能“处理完没提交”重复；手动提交用 `commitSync`（失败可重试、阻塞）/ `commitAsync`（不重试）。
- 正确姿势：业务处理成功后再提交位点；处理失败不提交，等重投。
- rebalance 时分区被回收，未提交位点会重复消费；用 `ConsumerRebalanceListener` 在 revoke 时提交。
- RocketMQ：返回 `CONSUME_SUCCESS` 表示成功；返回 `RECONSUME_LATER` 或抛异常表示失败，消息进重试队列。
- 重试队列 `%RETRY% + consumerGroup`，默认 16 次，间隔递增（10s、30s、1m、2m…2h），超过进死信 `%DLQ% + consumerGroup`。
- 广播消费失败不重试；顺序消费失败会阻塞当前队列重试，不会跳过。

**一句话**：生产确认解决“有没有到 Broker”，消费确认解决“有没有处理完”；两者都是“至少一次”，重复靠幂等消化。

### 5. 怎么保证消息不丢？

分三段看，任何一段放松都可能丢。

**生产端**

- Kafka：`acks=all` + `retries>0` + 幂等生产者；`replication.factor>=3`、`min.insync.replicas>=2`；`unclean.leader.election=false` 防止落后副本当 leader。
- RocketMQ：`syncSend` + 同步刷盘（`flushDiskType=SYNC_FLUSH`）+ 主从同步复制（`SYNC_MASTER`）；异步刷盘/异步复制在宕机瞬间可能丢。
- 发送失败要有兜底：重试、本地消息表、事务消息。

**Broker 端**

- Kafka 副本 ISR：`acks=all` 只保证写入 ISR；ISR 少于 `min.insync.replicas` 时生产直接失败（宁可不可用也不丢）。
- RocketMQ 主从/DLedger：同步复制 + 同步刷盘最稳；单机异步刷盘宕机会丢内存里的消息。

**消费端**

- 先处理业务，再提交位点/返回成功；不能先 ack 再处理。
- 处理失败让消息重投，不要 `catch` 后吞掉。
- 消费端崩溃：位点未提交，重启后会重投。

**端到端**

- “不丢”= 至少一次，不是恰好一次；要恰好一次得靠事务消息/幂等 + 去重。
- 监控：堆积、重试队列、死信数量、发送失败率。

### 6. 怎么保证幂等消费？

**为什么一定会重复**：生产重试、Broker 重投、消费失败重试、rebalance、网络超时（其实成功但以为失败）。

**五种方案**

1. **数据库唯一索引**：业务唯一键（如 `order_id`、`(user_id, voucher_id)`）建唯一索引，重复插入捕获 `DuplicateKeyException` 直接返回成功。最后防线。
2. **去重表**：`message_id` 唯一，消费前 insert，成功才处理；和业务在同一事务。
3. **状态机 + 条件更新**：`update ... where status = 1`，影响 0 行说明已处理；支付/关单最常用。
4. **Redis SETNX**：`setnx msgId` 成功才处理；注意“先占位后处理失败”会丢消息，最好处理成功后再标记，或设置合理 TTL。
5. **版本号/乐观锁**：`where version = ?`，更新成功才继续。

**幂等键怎么选**

- 消息 ID 只能防“同一条消息”重复；业务唯一键能防“不同消息表达同一业务”重复（比如用户重复下单）。
- 生产端重投通常复用业务 ID，所以业务键更可靠。

**exactly-once**

- Kafka 事务（`transactional.id` + `sendOffsetsToTransaction`）可以做到 consume-transform-produce 的原子；RocketMQ 事务消息只保证“本地事务与发消息”一致，消费端仍要幂等。
- 大多数业务用“至少一次 + 幂等”就够了。

**项目**

- 订单 ID 幂等（同一条消息重复投递）；用户 + 券查重（不同订单 ID 的重复下单）；状态条件更新（支付/关单）。
- 边界：`(user_id, voucher_id)` 没有唯一索引，极端并发下仍有理论窗口。

### 7. 顺序消息怎么实现？

**两种顺序**

- 全局有序：单分区/单队列 + 单消费者，吞吐差，几乎不用。
- 分区有序：按业务键把相关消息放到同一分区，消费端串行处理该分区；绝大多数场景够用。

**Kafka**

- 生产端按 key hash 选分区，同一 key 落同一分区；无 key 时用粘性分区器，批次内粘一个分区、批次间可能换。
- `max.in.flight.requests.per.connection <= 5` 且开启幂等，避免重试乱序；否则重试可能把后发的消息插到前面。
- 消费端一个分区只分给组内一个消费者，单线程处理即有序；多线程要自己按 key 分发到内存队列。
- 分区扩容会改变 key 映射，顺序可能被打乱。

**RocketMQ**

- 生产端 `MessageQueueSelector` 按 orderId 选队列；消费端 `MessageListenerOrderly` 对队列加锁，串行消费。
- 顺序消费失败会阻塞当前队列重试（本地重试），不会跳过；要评估堆积风险。
- 队列数固定，扩容队列也会改变映射。

**代价**

- 并发度下降（顺序 = 串行）；热点 key 会倾斜；失败阻塞影响吞吐。
- 项目：秒杀订单消息本身按订单 ID 独立，不需要全局顺序；如果要做订单状态事件顺序，按 orderId 选队列即可。

### 8. 延迟消息怎么实现？

**RocketMQ 4.x**

- 18 个固定延迟级别：1s、5s、10s、30s、1m、2m、3m、4m、5m、6m、7m、8m、9m、10m、20m、30m、1h、2h；发消息指定 `delayLevel`。
- 实现：消息先写 `SCHEDULE_TOPIC_XXXX`，`ScheduleMessageService` 定时扫描到期消息，转回真实 Topic。

**RocketMQ 5.x**

- 支持任意时间的定时消息（TimerWheel + TimerLog），精度秒级，不用再受 18 个级别限制。

**Kafka**

- 没有原生延迟消息；常用方案：
  - 外部调度：DB/Redis ZSet 存“到期时间 + 消息”，定时任务到点再发；
  - 延迟 Topic 分级 + 定时搬运；
  - 时间轮（Netty `HashedWheelTimer`）在应用内延迟发送。
- 注意应用重启会丢内存里的延迟任务，要持久化。

**RabbitMQ**

- TTL + 死信队列（消息过期进 DLX），或延迟插件。

**坑**

- 延迟级别固定、精度有限；大量延迟消息会占用 Broker 存储；延迟消息也可能重复/延迟，消费端仍要幂等 + 条件更新。
- 项目：订单超时关单用 `delayLevel=5`（1 分钟）发延迟消息，消费端 `where status=1` 条件更新，重复消费不会重复关单。

> **落到 NearGo**：秒杀请求用 `syncSend` 同步确认 Broker 收到；消费端按订单 ID 幂等 + 用户券查重；超时关单用延迟消息 + `where status=1` 条件更新；对账重投复用原订单 ID；失败重试交给 MQ 和 XXL-JOB。

## 附：一页速记

- **Java**：HashMap 数组+链表+红黑树；JVM 堆/栈/元空间；GC 可达性 + 分代。
- **并发**：线程池 7 参数；synchronized 锁升级；volatile 可见性不保证原子；CAS 有 ABA；AQS state + 队列；ThreadLocal 要 remove。
- **DB**：ACID = undo/redo/锁+MVCC；RR 默认；B+ 树 + 最左前缀 + 覆盖索引；分库分表最后做。
- **Redis**：5 结构 + RDB/AOF + 8 淘汰 + 三缓存问题 + 先库后删 + 分布式锁 Lua/看门狗。
- **MQ**：解耦削峰异步；Kafka 吞吐 vs RocketMQ 业务特性；分区有序；至少一次 + 幂等；延迟/死信。