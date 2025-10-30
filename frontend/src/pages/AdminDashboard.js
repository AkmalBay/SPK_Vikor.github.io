import { useState, useEffect } from "react";
import axios from "axios";
import { API } from "../App";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { toast } from "sonner";

const AdminDashboard = ({ user, onLogout }) => {
  const [karyawanList, setKaryawanList] = useState([]);
  const [penilaianList, setPenilaianList] = useState([]);
  const [selectedPeriode, setSelectedPeriode] = useState("");
  const [openKaryawan, setOpenKaryawan] = useState(false);
  const [openPenilaian, setOpenPenilaian] = useState(false);
  const [editingKaryawan, setEditingKaryawan] = useState(null);
  const [karyawanForm, setKaryawanForm] = useState({ nama_karyawan: "", departemen: "" });
  const [penilaianForm, setPenilaianForm] = useState({
    periode: "",
    karyawan_id: "",
    C1_value: 0,
    C2_value: 1,
    C3_value: 1,
    C4_value: 1
  });

  useEffect(() => {
    fetchKaryawan();
    initData();
  }, []);

  useEffect(() => {
    if (selectedPeriode) {
      fetchPenilaian(selectedPeriode);
    }
  }, [selectedPeriode]);

  const initData = async () => {
    try {
      await axios.post(`${API}/init-data`);
    } catch (error) {
      console.error("Init data error:", error);
    }
  };

  const fetchKaryawan = async () => {
    try {
      const response = await axios.get(`${API}/karyawan`);
      setKaryawanList(response.data);
    } catch (error) {
      toast.error("Gagal memuat data karyawan");
    }
  };

  const fetchPenilaian = async (periode) => {
    try {
      const response = await axios.get(`${API}/penilaian?periode=${periode}`);
      setPenilaianList(response.data);
    } catch (error) {
      toast.error("Gagal memuat data penilaian");
    }
  };

  const handleKaryawanSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editingKaryawan) {
        await axios.put(`${API}/karyawan/${editingKaryawan.id}`, karyawanForm);
        toast.success("Karyawan berhasil diupdate");
      } else {
        await axios.post(`${API}/karyawan`, karyawanForm);
        toast.success("Karyawan berhasil ditambahkan");
      }
      setOpenKaryawan(false);
      setKaryawanForm({ nama_karyawan: "", departemen: "" });
      setEditingKaryawan(null);
      fetchKaryawan();
    } catch (error) {
      toast.error(error.response?.data?.detail || "Terjadi kesalahan");
    }
  };

  const handleDeleteKaryawan = async (id) => {
    if (!window.confirm("Yakin ingin menghapus karyawan ini?")) return;
    try {
      await axios.delete(`${API}/karyawan/${id}`);
      toast.success("Karyawan berhasil dihapus");
      fetchKaryawan();
    } catch (error) {
      toast.error("Gagal menghapus karyawan");
    }
  };

  const handlePenilaianSubmit = async (e) => {
    e.preventDefault();
    try {
      await axios.post(`${API}/penilaian`, penilaianForm);
      toast.success("Penilaian berhasil disimpan");
      setOpenPenilaian(false);
      setPenilaianForm({
        periode: "",
        karyawan_id: "",
        C1_value: 0,
        C2_value: 1,
        C3_value: 1,
        C4_value: 1
      });
      if (selectedPeriode) {
        fetchPenilaian(selectedPeriode);
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || "Terjadi kesalahan");
    }
  };

  const openEditKaryawan = (karyawan) => {
    setEditingKaryawan(karyawan);
    setKaryawanForm({
      nama_karyawan: karyawan.nama_karyawan,
      departemen: karyawan.departemen
    });
    setOpenKaryawan(true);
  };

  return (
    <div className="min-h-screen bg-slate-50" data-testid="admin-dashboard">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Admin Dashboard</h1>
            <p className="text-sm text-slate-600">Selamat datang, {user.nama_lengkap}</p>
          </div>
          <Button onClick={onLogout} variant="outline" data-testid="logout-button">
            Logout
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Tabs defaultValue="karyawan" className="w-full">
          <TabsList className="mb-6">
            <TabsTrigger value="karyawan" data-testid="tab-karyawan">Data Karyawan</TabsTrigger>
            <TabsTrigger value="penilaian" data-testid="tab-penilaian">Penilaian Bulanan</TabsTrigger>
          </TabsList>

          {/* Karyawan Tab */}
          <TabsContent value="karyawan">
            <div className="bg-white rounded-lg shadow border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <h2 className="text-xl font-semibold text-slate-800">Data Karyawan</h2>
                <Dialog open={openKaryawan} onOpenChange={setOpenKaryawan}>
                  <DialogTrigger asChild>
                    <Button
                      data-testid="add-karyawan-button"
                      onClick={() => {
                        setEditingKaryawan(null);
                        setKaryawanForm({ nama_karyawan: "", departemen: "" });
                      }}
                      className="bg-blue-900 hover:bg-blue-800"
                    >
                      + Tambah Karyawan
                    </Button>
                  </DialogTrigger>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>{editingKaryawan ? "Edit Karyawan" : "Tambah Karyawan"}</DialogTitle>
                    </DialogHeader>
                    <form onSubmit={handleKaryawanSubmit} className="space-y-4">
                      <div>
                        <Label>Nama Karyawan</Label>
                        <Input
                          data-testid="karyawan-nama-input"
                          value={karyawanForm.nama_karyawan}
                          onChange={(e) => setKaryawanForm({ ...karyawanForm, nama_karyawan: e.target.value })}
                          required
                        />
                      </div>
                      <div>
                        <Label>Departemen</Label>
                        <Input
                          data-testid="karyawan-departemen-input"
                          value={karyawanForm.departemen}
                          onChange={(e) => setKaryawanForm({ ...karyawanForm, departemen: e.target.value })}
                          required
                        />
                      </div>
                      <Button type="submit" className="w-full bg-blue-900 hover:bg-blue-800" data-testid="submit-karyawan">
                        {editingKaryawan ? "Update" : "Simpan"}
                      </Button>
                    </form>
                  </DialogContent>
                </Dialog>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full border-collapse" data-testid="karyawan-table">
                  <thead>
                    <tr className="bg-slate-100 border-b border-slate-300">
                      <th className="px-4 py-3 text-left text-sm font-semibold text-slate-700">Nama Karyawan</th>
                      <th className="px-4 py-3 text-left text-sm font-semibold text-slate-700">Departemen</th>
                      <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">Aksi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {karyawanList.map((k) => (
                      <tr key={k.id} className="border-b border-slate-200 hover:bg-slate-50">
                        <td className="px-4 py-3 text-sm text-slate-700">{k.nama_karyawan}</td>
                        <td className="px-4 py-3 text-sm text-slate-700">{k.departemen}</td>
                        <td className="px-4 py-3 text-center">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => openEditKaryawan(k)}
                            className="mr-2"
                            data-testid={`edit-karyawan-${k.id}`}
                          >
                            Edit
                          </Button>
                          <Button
                            size="sm"
                            variant="destructive"
                            onClick={() => handleDeleteKaryawan(k.id)}
                            data-testid={`delete-karyawan-${k.id}`}
                          >
                            Hapus
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </TabsContent>

          {/* Penilaian Tab */}
          <TabsContent value="penilaian">
            <div className="bg-white rounded-lg shadow border border-slate-200 p-6">
              <div className="flex justify-between items-center mb-6">
                <div className="flex items-center gap-4">
                  <h2 className="text-xl font-semibold text-slate-800">Penilaian Bulanan</h2>
                  <div>
                    <Input
                      type="month"
                      value={selectedPeriode}
                      onChange={(e) => setSelectedPeriode(e.target.value)}
                      data-testid="periode-selector"
                      className="border-slate-300"
                    />
                  </div>
                </div>
                <Dialog open={openPenilaian} onOpenChange={setOpenPenilaian}>
                  <DialogTrigger asChild>
                    <Button
                      data-testid="add-penilaian-button"
                      className="bg-blue-900 hover:bg-blue-800"
                      onClick={() => setPenilaianForm({
                        periode: selectedPeriode || "",
                        karyawan_id: "",
                        C1_value: 0,
                        C2_value: 1,
                        C3_value: 1,
                        C4_value: 1
                      })}
                    >
                      + Tambah Penilaian
                    </Button>
                  </DialogTrigger>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>Tambah Penilaian</DialogTitle>
                    </DialogHeader>
                    <form onSubmit={handlePenilaianSubmit} className="space-y-4">
                      <div>
                        <Label>Periode (YYYY-MM)</Label>
                        <Input
                          type="month"
                          data-testid="penilaian-periode-input"
                          value={penilaianForm.periode}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, periode: e.target.value })}
                          required
                        />
                      </div>
                      <div>
                        <Label>Karyawan</Label>
                        <select
                          data-testid="penilaian-karyawan-select"
                          value={penilaianForm.karyawan_id}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, karyawan_id: e.target.value })}
                          className="w-full px-3 py-2 border border-slate-300 rounded-md"
                          required
                        >
                          <option value="">Pilih Karyawan</option>
                          {karyawanList.map((k) => (
                            <option key={k.id} value={k.id}>
                              {k.nama_karyawan} - {k.departemen}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <Label>C1 - Absensi (jumlah ketidakhadiran)</Label>
                        <Input
                          type="number"
                          data-testid="penilaian-c1-input"
                          min="0"
                          value={penilaianForm.C1_value}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, C1_value: parseFloat(e.target.value) })}
                          required
                        />
                      </div>
                      <div>
                        <Label>C2 - Kualitas Hasil Kerja (1-5)</Label>
                        <Input
                          type="number"
                          data-testid="penilaian-c2-input"
                          min="1"
                          max="5"
                          value={penilaianForm.C2_value}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, C2_value: parseFloat(e.target.value) })}
                          required
                        />
                      </div>
                      <div>
                        <Label>C3 - Kedisiplinan Waktu (1-5)</Label>
                        <Input
                          type="number"
                          data-testid="penilaian-c3-input"
                          min="1"
                          max="5"
                          value={penilaianForm.C3_value}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, C3_value: parseFloat(e.target.value) })}
                          required
                        />
                      </div>
                      <div>
                        <Label>C4 - Sikap & Kerjasama Tim (1-5)</Label>
                        <Input
                          type="number"
                          data-testid="penilaian-c4-input"
                          min="1"
                          max="5"
                          value={penilaianForm.C4_value}
                          onChange={(e) => setPenilaianForm({ ...penilaianForm, C4_value: parseFloat(e.target.value) })}
                          required
                        />
                      </div>
                      <Button type="submit" className="w-full bg-blue-900 hover:bg-blue-800" data-testid="submit-penilaian">
                        Simpan Penilaian
                      </Button>
                    </form>
                  </DialogContent>
                </Dialog>
              </div>

              {selectedPeriode && (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse" data-testid="penilaian-table">
                    <thead>
                      <tr className="bg-slate-100 border-b border-slate-300">
                        <th className="px-4 py-3 text-left text-sm font-semibold text-slate-700">Karyawan</th>
                        <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">C1</th>
                        <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">C2</th>
                        <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">C3</th>
                        <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">C4</th>
                      </tr>
                    </thead>
                    <tbody>
                      {penilaianList.map((p) => {
                        const karyawan = karyawanList.find((k) => k.id === p.karyawan_id);
                        return (
                          <tr key={p.id} className="border-b border-slate-200 hover:bg-slate-50">
                            <td className="px-4 py-3 text-sm text-slate-700">
                              {karyawan ? karyawan.nama_karyawan : "Unknown"}
                            </td>
                            <td className="px-4 py-3 text-center text-sm text-slate-700">{p.C1_value}</td>
                            <td className="px-4 py-3 text-center text-sm text-slate-700">{p.C2_value}</td>
                            <td className="px-4 py-3 text-center text-sm text-slate-700">{p.C3_value}</td>
                            <td className="px-4 py-3 text-center text-sm text-slate-700">{p.C4_value}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default AdminDashboard;