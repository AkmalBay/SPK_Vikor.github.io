import { useState, useEffect } from "react";
import axios from "axios";
import { API } from "../App";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { toast } from "sonner";

const ManajerDashboard = ({ user, onLogout }) => {
  const [kriteriaList, setKriteriaList] = useState([]);
  const [hasilList, setHasilList] = useState([]);
  const [selectedPeriode, setSelectedPeriode] = useState("");
  const [bobotForm, setBobotForm] = useState({});
  const [openBobot, setOpenBobot] = useState(false);
  const [calculating, setCalculating] = useState(false);

  useEffect(() => {
    fetchKriteria();
  }, []);

  useEffect(() => {
    if (selectedPeriode) {
      fetchHasil(selectedPeriode);
    }
  }, [selectedPeriode]);

  const fetchKriteria = async () => {
    try {
      const response = await axios.get(`${API}/kriteria`);
      setKriteriaList(response.data);
      const bobotObj = {};
      response.data.forEach((k) => {
        bobotObj[k.kode] = k.bobot;
      });
      setBobotForm(bobotObj);
    } catch (error) {
      toast.error("Gagal memuat data kriteria");
    }
  };

  const fetchHasil = async (periode) => {
    try {
      const response = await axios.get(`${API}/vikor/hasil?periode=${periode}`);
      setHasilList(response.data);
    } catch (error) {
      console.error("Hasil belum tersedia");
      setHasilList([]);
    }
  };

  const handleBobotSubmit = async (e) => {
    e.preventDefault();
    const kriteria = Object.keys(bobotForm).map((kode) => ({
      kode,
      bobot: bobotForm[kode]
    }));

    try {
      await axios.put(`${API}/kriteria/bobot`, { kriteria });
      toast.success("Bobot kriteria berhasil diupdate");
      setOpenBobot(false);
      fetchKriteria();
    } catch (error) {
      toast.error(error.response?.data?.detail || "Terjadi kesalahan");
    }
  };

  const handleCalculateVikor = async () => {
    if (!selectedPeriode) {
      toast.error("Pilih periode terlebih dahulu");
      return;
    }

    setCalculating(true);
    try {
      await axios.post(`${API}/vikor/calculate`, { periode: selectedPeriode });
      toast.success("Perhitungan VIKOR berhasil!");
      fetchHasil(selectedPeriode);
    } catch (error) {
      toast.error(error.response?.data?.detail || "Gagal menghitung VIKOR");
    } finally {
      setCalculating(false);
    }
  };

  const handleDownloadPDF = async () => {
    if (!selectedPeriode) {
      toast.error("Pilih periode terlebih dahulu");
      return;
    }

    try {
      const response = await axios.get(`${API}/vikor/download-pdf?periode=${selectedPeriode}`, {
        responseType: "blob"
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `laporan_vikor_${selectedPeriode}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success("Laporan PDF berhasil diunduh");
    } catch (error) {
      toast.error("Gagal mengunduh laporan");
    }
  };

  const totalBobot = Object.values(bobotForm).reduce((a, b) => a + b, 0);

  return (
    <div className="min-h-screen bg-slate-50" data-testid="manajer-dashboard">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex justify-between items-center">
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Manajer Dashboard</h1>
            <p className="text-sm text-slate-600">Selamat datang, {user.nama_lengkap}</p>
          </div>
          <Button onClick={onLogout} variant="outline" data-testid="logout-button">
            Logout
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {/* Kriteria Card */}
        <div className="bg-white rounded-lg shadow border border-slate-200 p-6">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-xl font-semibold text-slate-800">Bobot Kriteria</h2>
            <Dialog open={openBobot} onOpenChange={setOpenBobot}>
              <DialogTrigger asChild>
                <Button data-testid="edit-bobot-button" className="bg-blue-900 hover:bg-blue-800">
                  Edit Bobot
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Edit Bobot Kriteria</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleBobotSubmit} className="space-y-4">
                  {kriteriaList.map((k) => (
                    <div key={k.kode}>
                      <Label>
                        {k.kode} - {k.nama} ({k.tipe})
                      </Label>
                      <Input
                        type="number"
                        step="0.01"
                        data-testid={`bobot-${k.kode}-input`}
                        value={bobotForm[k.kode] || 0}
                        onChange={(e) => setBobotForm({ ...bobotForm, [k.kode]: parseFloat(e.target.value) })}
                        required
                      />
                    </div>
                  ))}
                  <div className="text-sm text-slate-600">
                    Total Bobot: <span className={totalBobot === 100 ? "text-green-600 font-semibold" : "text-red-600 font-semibold"}>{totalBobot.toFixed(2)}%</span>
                    {totalBobot !== 100 && <span className="block text-red-600">Harus 100%</span>}
                  </div>
                  <Button type="submit" className="w-full bg-blue-900 hover:bg-blue-800" data-testid="submit-bobot">
                    Simpan Bobot
                  </Button>
                </form>
              </DialogContent>
            </Dialog>
          </div>

          <div className="grid grid-cols-2 gap-4">
            {kriteriaList.map((k) => (
              <div key={k.kode} className="border border-slate-200 rounded-lg p-4">
                <div className="flex justify-between items-start mb-2">
                  <span className="font-semibold text-slate-800">{k.kode} - {k.nama}</span>
                  <span className="text-blue-900 font-bold">{k.bobot}%</span>
                </div>
                <p className="text-xs text-slate-600">{k.deskripsi}</p>
                <span className="inline-block mt-2 px-2 py-1 bg-slate-100 text-xs rounded">{k.tipe}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Perhitungan VIKOR */}
        <div className="bg-white rounded-lg shadow border border-slate-200 p-6">
          <h2 className="text-xl font-semibold text-slate-800 mb-4">Perhitungan VIKOR</h2>
          <div className="flex gap-4 items-end mb-6">
            <div className="flex-1">
              <Label>Pilih Periode</Label>
              <Input
                type="month"
                value={selectedPeriode}
                onChange={(e) => setSelectedPeriode(e.target.value)}
                data-testid="periode-selector"
                className="mt-1"
              />
            </div>
            <Button
              onClick={handleCalculateVikor}
              disabled={calculating || !selectedPeriode}
              data-testid="calculate-vikor-button"
              className="bg-blue-900 hover:bg-blue-800"
            >
              {calculating ? "Menghitung..." : "Proses Hitung"}
            </Button>
          </div>
        </div>

        {/* Hasil Ranking */}
        {hasilList.length > 0 && (
          <div className="bg-white rounded-lg shadow border border-slate-200 p-6">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-xl font-semibold text-slate-800">Hasil Ranking - Periode {selectedPeriode}</h2>
              <Button
                onClick={handleDownloadPDF}
                data-testid="download-pdf-button"
                className="bg-green-700 hover:bg-green-600"
              >
                Download Laporan PDF
              </Button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse" data-testid="hasil-table">
                <thead>
                  <tr className="bg-slate-100 border-b border-slate-300">
                    <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">Ranking</th>
                    <th className="px-4 py-3 text-left text-sm font-semibold text-slate-700">Nama Karyawan</th>
                    <th className="px-4 py-3 text-center text-sm font-semibold text-slate-700">Nilai Q</th>
                  </tr>
                </thead>
                <tbody>
                  {hasilList.map((h) => (
                    <tr key={h.id} className={`border-b border-slate-200 ${h.ranking === 1 ? 'bg-yellow-50' : 'hover:bg-slate-50'}`}>
                      <td className="px-4 py-3 text-center">
                        {h.ranking === 1 && (
                          <span className="inline-flex items-center justify-center w-8 h-8 bg-yellow-400 text-white rounded-full font-bold" data-testid="rank-1-badge">
                            {h.ranking}
                          </span>
                        )}
                        {h.ranking !== 1 && (
                          <span className="font-semibold text-slate-700">{h.ranking}</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-sm text-slate-700 font-medium">{h.nama_karyawan}</td>
                      <td className="px-4 py-3 text-center text-sm text-slate-700">{h.Q.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default ManajerDashboard;